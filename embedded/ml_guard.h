#ifndef ML_GUARD_H
#define ML_GUARD_H
#include "spine_core.h"
/* Engineering signal guards, not diagnostic or clinical confidence criteria. */
enum {ML_BAD_NUMBER=1,ML_ACCEL_CLIP=2,ML_GYRO_CLIP=4,ML_FREEFALL=8};
typedef struct {int candidate,stable;unsigned streak,disagreement;} ml_guard_t;
void ml_guard_reset(ml_guard_t *g);
unsigned ml_window_quality(const float signal[100][18]);
int ml_guard_update(ml_guard_t *g,spine_prediction_t p,unsigned quality);
#endif
