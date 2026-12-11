#ifndef SERVO_ALERT_H
#define SERVO_ALERT_H
#include <stdbool.h>
void servo_alert_init(void);
void servo_alert_update(bool eligible,bool alert);
bool servo_alert_command(const char *command);
void servo_alert_report(void);
void servo_alert_stop(void);
#endif
