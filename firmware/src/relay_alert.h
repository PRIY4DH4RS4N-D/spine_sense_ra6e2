#ifndef RELAY_ALERT_H
#define RELAY_ALERT_H
#include <stdbool.h>
#include <stdint.h>
void relay_alert_init(void);
void relay_alert_update(bool valid,uint32_t deviation_ms,uint32_t trigger_ms);
void relay_alert_tick(bool armed);
void relay_alert_stop(void);
void relay_alert_report(void);
#endif
