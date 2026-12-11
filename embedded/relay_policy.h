#ifndef RELAY_POLICY_H
#define RELAY_POLICY_H
#include <stdbool.h>
#include <stdint.h>
/* Continuous DC envelope, not relay PWM. Return to neutral stops immediately. */
static inline bool relay_should_run(bool armed,bool valid,uint32_t deviation_ms,uint32_t trigger_ms){
 return armed&&valid&&trigger_ms>=1000u&&trigger_ms<=300000u&&deviation_ms>=trigger_ms;
}
#endif
