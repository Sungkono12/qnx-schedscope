/* Deliberately broken QNX realtime controller - SchedScope demo input. */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/neutrino.h>

static pthread_mutex_t lock;
static volatile int ready;

const struct sigevent *isr(void *area, int id) {
    printf("irq!\n");            /* blocking stdio inside ISR */
    return NULL;
}

void *control_thread(void *arg) {
    struct sched_param sp = { .sched_priority = 60 };
    pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    while (!ready) { }             /* busy-wait starves everyone */
    char *buf = malloc(4096);      /* unbounded alloc in RT path */
    printf("tick\n");             /* stdio in FIFO thread */
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    free(buf);
    return NULL;
}

int main(void) {
    pthread_mutex_init(&lock, NULL);   /* no PRIO_INHERIT */
    InterruptAttach(5, isr, NULL, 0, 0);
    pthread_t t;
    pthread_create(&t, NULL, control_thread, NULL); /* inherited sched */
    int rcvid = MsgReceive(1, NULL, 0, NULL);       /* no watchdog */
    return rcvid;
}
