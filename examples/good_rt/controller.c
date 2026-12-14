/* Clean QNX realtime controller - SchedScope should report nothing. */
#include <pthread.h>
#include <time.h>
#include <sys/neutrino.h>

static pthread_mutex_t lock;
static struct sigevent intr_event;

const struct sigevent *isr(void *area, int id) {
    return &intr_event;            /* ISR only returns an event */
}

void *control_thread(void *arg) {
    struct sched_param sp = { .sched_priority = 60 };
    pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    InterruptWait(0, NULL);
    return NULL;
}

int main(void) {
    pthread_mutexattr_t mattr;
    pthread_mutexattr_init(&mattr);
    pthread_mutexattr_setprotocol(&mattr, PTHREAD_PRIO_INHERIT);
    pthread_mutex_init(&lock, &mattr);
    int id = InterruptAttach(5, isr, NULL, 0, 0);
    InterruptUnmask(5, id);
    pthread_attr_t attr;
    pthread_attr_init(&attr);
    pthread_attr_setschedpolicy(&attr, SCHED_FIFO);
    pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED);
    pthread_t t;
    pthread_create(&t, &attr, control_thread, NULL);
    struct sigevent pulse = { .sigev_notify = SIGEV_PULSE };
    timer_t timer; timer_create(CLOCK_MONOTONIC, &pulse, &timer);
    int rcvid = MsgReceive(1, NULL, 0, NULL);
    return rcvid;
}
