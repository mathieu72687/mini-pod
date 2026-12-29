/* podgw: one pod on a CAN bus <-> an MQTT broker. One thread, one poll() loop. */
#define _GNU_SOURCE
#include <errno.h>
#include <net/if.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#include <linux/can.h>
#include <linux/can/raw.h>
#include <mosquitto.h>

#include "frame.h"

#define OFFLINE_AFTER_MS 3000
#define RECONNECT_MS     1000
#define TICK_MS          250 /* longest sleep in poll(): how late a timeout can be noticed */
#define KEEPALIVE_S      10

struct gateway {
	int can;
	struct mosquitto *mqtt;
	bool connected; /* the broker has accepted us */
	char status_topic[80];
	char availability_topic[80];
	char light_topic[80];

	struct status last; /* last valid status */
	bool has_last;
	bool online;
	int64_t last_ms;
	uint32_t lost;
	uint32_t rejected;
	uint8_t command_counter;
};

static void die(const char *what)
{
	fprintf(stderr, "podgw: %s: %s\n", what, strerror(errno));
	exit(1); /* systemd starts it again */
}

static int64_t now_ms(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t); /* not the wall clock, which NTP can move */
	return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

/* To MQTT */

static void publish(struct gateway *gw, const char *topic, const char *text)
{
	/* QoS 0 is enough: what is lost with a connection is published again by on_connect(). */
	if (gw->connected) {
		mosquitto_publish(gw->mqtt, NULL, topic, (int)strlen(text), text, 0, true);
	}
}

static void publish_status(struct gateway *gw)
{
	char json[160];

	frame_status_json(&gw->last, gw->lost, gw->rejected, json, sizeof json);
	publish(gw, gw->status_topic, json);
}

static void set_online(struct gateway *gw, bool online)
{
	gw->online = online;
	fprintf(stderr, "podgw: pod %s\n", online ? "online" : "offline");
	publish(gw, gw->availability_topic, online ? "online" : "offline");
}

/* From CAN */

static int can_open(const char *name)
{
	int fd = socket(PF_CAN, SOCK_RAW | SOCK_NONBLOCK | SOCK_CLOEXEC, CAN_RAW);
	if (fd < 0) {
		die("CAN socket");
	}

	/* The kernel only gives us status messages: 11-bit identifier, not a remote request. */
	struct can_filter filter = {
		.can_id = FRAME_STATUS_ID,
		.can_mask = CAN_SFF_MASK | CAN_EFF_FLAG | CAN_RTR_FLAG,
	};
	if (setsockopt(fd, SOL_CAN_RAW, CAN_RAW_FILTER, &filter, sizeof filter) < 0) {
		die("CAN filter");
	}

	struct ifreq ifr = {0};
	snprintf(ifr.ifr_name, sizeof ifr.ifr_name, "%s", name);
	if (ioctl(fd, SIOCGIFINDEX, &ifr) < 0) {
		die(name);
	}
	struct sockaddr_can addr = {.can_family = AF_CAN, .can_ifindex = ifr.ifr_ifindex};
	if (bind(fd, (struct sockaddr *)&addr, sizeof addr) < 0) {
		die("CAN bind");
	}
	return fd;
}

static void on_can_readable(struct gateway *gw)
{
	struct can_frame frame;
	struct status status;

	if (read(gw->can, &frame, sizeof frame) < 0) {
		if (errno == ENETDOWN || errno == EAGAIN) {
			return; /* interface down: the socket works again when it comes back up */
		}
		die("CAN read");
	}
	if (!frame_read_status(frame.data, frame.can_dlc, &status)) {
		gw->rejected++;
		return;
	}
	if (gw->online) { /* after a silence the pod may have restarted: its counter says nothing */
		gw->lost += frame_lost(gw->last.counter, status.counter);
	}
	gw->last = status;
	gw->has_last = true;
	gw->last_ms = now_ms();
	publish_status(gw);
	if (!gw->online) {
		set_online(gw, true);
	}
}

/* From MQTT. libmosquitto calls these from inside mosquitto_loop_*(): same thread, no lock needed. */

static void on_connect(struct mosquitto *mqtt, void *user, int result)
{
	struct gateway *gw = user;

	if (result != 0) {
		fprintf(stderr, "podgw: broker refused us: %s\n", mosquitto_connack_string(result));
		return;
	}
	fprintf(stderr, "podgw: broker connected\n");
	gw->connected = true;
	mosquitto_subscribe(mqtt, NULL, gw->light_topic, 1);
	if (gw->has_last) {
		publish_status(gw);
	}
	publish(gw, gw->availability_topic, gw->online ? "online" : "offline");
}

static void on_disconnect(struct mosquitto *mqtt, void *user, int reason)
{
	struct gateway *gw = user;

	(void)mqtt;
	gw->connected = false;
	fprintf(stderr, "podgw: broker lost: %s\n", mosquitto_strerror(reason));
}

static void on_message(struct mosquitto *mqtt, void *user, const struct mosquitto_message *msg)
{
	struct gateway *gw = user;
	int light = frame_parse_light(msg->payload, (size_t)msg->payloadlen);

	(void)mqtt;
	/* A retained command would be replayed at each reconnection, long after the user's click. */
	if (msg->retain || light < 0) {
		fprintf(stderr, "podgw: light command ignored\n");
		return;
	}
	struct can_frame frame = {.can_id = FRAME_COMMAND_ID, .can_dlc = FRAME_SIZE};
	frame_write_command(frame.data, (uint8_t)light, gw->command_counter++);
	if (write(gw->can, &frame, sizeof frame) < 0) {
		fprintf(stderr, "podgw: light command not sent: %s\n", strerror(errno));
	}
}

int main(int argc, char **argv)
{
	if (argc < 3 || argc > 5) {
		fprintf(stderr, "usage: podgw <can interface> <pod id> [broker host] [broker port]\n");
		return 2;
	}
	const char *id = argv[2];
	const char *host = argc > 3 ? argv[3] : "localhost";
	int port = argc > 4 ? atoi(argv[4]) : 1883;

	struct gateway gw = {0};
	snprintf(gw.status_topic, sizeof gw.status_topic, "pod/%s/status", id);
	snprintf(gw.availability_topic, sizeof gw.availability_topic, "pod/%s/availability", id);
	snprintf(gw.light_topic, sizeof gw.light_topic, "pod/%s/light/set", id);
	gw.can = can_open(argv[1]);

	char client_id[80];
	snprintf(client_id, sizeof client_id, "podgw-%s", id);
	mosquitto_lib_init();
	gw.mqtt = mosquitto_new(client_id, true, &gw);
	if (gw.mqtt == NULL) {
		die("mosquitto_new");
	}
	mosquitto_connect_callback_set(gw.mqtt, on_connect);
	mosquitto_disconnect_callback_set(gw.mqtt, on_disconnect);
	mosquitto_message_callback_set(gw.mqtt, on_message);
	/* The broker publishes this for us if we vanish. We never disconnect politely, not even when
	 * systemd stops us, so there is no signal handler: the will covers every kind of end. */
	if (mosquitto_will_set(gw.mqtt, gw.availability_topic, 7, "offline", 0, true) != MOSQ_ERR_SUCCESS) {
		fprintf(stderr, "podgw: bad pod id\n");
		return 2;
	}
	/* If the broker is not there yet, the loop below tries again. */
	mosquitto_connect(gw.mqtt, host, port, KEEPALIVE_S);
	int64_t next_try_ms = now_ms() + RECONNECT_MS;

	for (;;) {
		struct pollfd fds[2] = {
			{.fd = gw.can, .events = POLLIN},
			{.fd = mosquitto_socket(gw.mqtt), .events = POLLIN}, /* -1 if disconnected: ignored */
		};
		if (mosquitto_want_write(gw.mqtt)) {
			fds[1].events |= POLLOUT;
		}
		if (poll(fds, 2, TICK_MS) < 0 && errno != EINTR) {
			die("poll");
		}
		if (fds[0].revents) {
			on_can_readable(&gw);
		}
		if (fds[1].revents & ~POLLOUT) {
			mosquitto_loop_read(gw.mqtt, 1);
		}
		if (fds[1].revents & POLLOUT) {
			mosquitto_loop_write(gw.mqtt, 1);
		}
		mosquitto_loop_misc(gw.mqtt); /* keepalive */

		int64_t now = now_ms();
		if (gw.online && now - gw.last_ms >= OFFLINE_AFTER_MS) {
			set_online(&gw, false);
		}
		if (mosquitto_socket(gw.mqtt) < 0 && now >= next_try_ms) {
			mosquitto_reconnect(gw.mqtt);
			next_try_ms = now_ms() + RECONNECT_MS;
		}
	}
}
