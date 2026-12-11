#include "ml_guard.h"
#include <math.h>
void ml_guard_reset(ml_guard_t *g){g->candidate=g->stable=-1;g->streak=g->disagreement=0;}
unsigned ml_window_quality(const float signal[100][18]){
 unsigned quality=0;
 for(unsigned t=0;t<100;t++)for(unsigned s=0;s<3;s++){
  float norm=0;
  for(unsigned c=0;c<6;c++){
   float v=signal[t][s*6+c];
   if(!isfinite(v)){quality|=ML_BAD_NUMBER;continue;}
   if(c<3){if(fabsf(v)>=1.99f)quality|=ML_ACCEL_CLIP;norm+=v*v;}
   else if(fabsf(v)>=249.f)quality|=ML_GYRO_CLIP;
  }
  if(norm<.04f)quality|=ML_FREEFALL;
 }
 return quality;
}
int ml_guard_update(ml_guard_t *g,spine_prediction_t p,unsigned quality){
 if(quality||!p.valid||p.class_id<0||p.class_id>4||!isfinite(p.vote)||p.vote<.6f||p.vote>1.f){ml_guard_reset(g);return -1;}
 if(g->candidate==p.class_id){if(g->streak<3)g->streak++;}
 else{g->candidate=p.class_id;g->streak=1;}
 if(g->stable>=0&&p.class_id!=g->stable){if(++g->disagreement>=4)g->stable=-1;}else g->disagreement=0;
 if(g->streak>=3){g->stable=g->candidate;g->disagreement=0;}
 return g->stable;
}
