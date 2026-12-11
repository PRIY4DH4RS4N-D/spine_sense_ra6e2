#ifndef SERVO_POLICY_H
#define SERVO_POLICY_H
#include <stdint.h>
#include <stdbool.h>
/* Tick is 20 ms. Fixed pulse limits are engineering bounds, NOT force limits. */
#define SERVO_BURST_TICKS 500u
#define SERVO_SETTLE_TICKS 10u
#define SERVO_DIRECTION_CHANGES_PER_SECOND 10u
#define SERVO_PROFILE_ID 5u
#define SERVO_LOW_US 1300u
#define SERVO_HIGH_US 1700u
#define SERVO_NEUTRAL_US 1500u
typedef struct {uint32_t tick,last_main,lease,started,last_cue,cues,tests,aborts;uint16_t pulse_us;uint8_t armed,phase,testing,consumed,has_cued,reason,relay_enabled;} servo_policy_t;
void servo_policy_init(servo_policy_t *s);
void servo_policy_stop(servo_policy_t *s,unsigned reason);
bool servo_policy_arm(servo_policy_t *s,bool eligible,bool alert);
bool servo_policy_arm_outputs(servo_policy_t *s,bool eligible,bool alert,bool relay_enabled);
bool servo_policy_test(servo_policy_t *s);
bool servo_policy_visible_test(servo_policy_t *s);
void servo_policy_tick(servo_policy_t *s,bool eligible,bool alert);
#endif
