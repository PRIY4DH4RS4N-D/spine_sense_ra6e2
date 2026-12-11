#ifndef SPINE_CORE_H
#define SPINE_CORE_H
#include <stdint.h>
#include <stdbool.h>
#include "spine_model.h"
#define SPINE_WINDOW 100
#define SPINE_SENSORS 3
typedef struct { float acc[3][3],gyro[3][3]; } spine_reference_t;
typedef struct { int class_id;float vote;bool valid; } spine_prediction_t;
typedef struct { float forward,extension,lateral,axial_rate; } spine_angles_t;
typedef struct {
 uint8_t profile_id,configured,clinician_confirmed,enabled_mask;
 float neutral_deg,sustained_s,clear_s;
 float limit_deg[5],duration_s[5];
 uint8_t sensor_mask;
} spine_restriction_t;
typedef struct {
 float non_neutral_s,clear_elapsed_s,restricted_s[5];
 uint8_t sustained,alert,alert_class;
 uint32_t last_ms;
} spine_alert_state_t;
void spine_features(const float signal[SPINE_WINDOW][18],const spine_reference_t *ref,float features[SPINE_FEATURE_COUNT]);
void spine_from_physical(const int16_t input[3][6],float model_channels[18]);
void spine_instant(const float raw[18],const spine_reference_t *ref,spine_angles_t values[3]);
bool spine_reference_parse(const char *payload,spine_reference_t *reference);
spine_prediction_t spine_predict(const float features[SPINE_FEATURE_COUNT]);
void spine_alert_reset(spine_alert_state_t *state);
int spine_alert_update(spine_alert_state_t *state,const spine_restriction_t *config,const spine_angles_t values[3],int movement,uint32_t ms,bool valid);
#endif
