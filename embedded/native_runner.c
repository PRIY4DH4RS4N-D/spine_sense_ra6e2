/* Offline parity runner. No device access. Binary input is synthetic fixtures. */
#include "spine_core.h"
#include <stdio.h>
#include <string.h>
#include <io.h>
#include <fcntl.h>
int main(int argc,char **argv){
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
 uint32_t count;if(fread(&count,sizeof(count),1,stdin)!=1)return 1;
 bool raw=argc>1&&strcmp(argv[1],"--raw")==0;
 float features[SPINE_FEATURE_COUNT];static float signal[SPINE_WINDOW][18];spine_reference_t ref;
 for(uint32_t n=0;n<count;n++){
  if(raw){if(fread(&ref,sizeof(ref),1,stdin)!=1||fread(signal,sizeof(signal),1,stdin)!=1)return 2;spine_features(signal,&ref,features);}
  else if(fread(features,sizeof(features),1,stdin)!=1)return 3;
  spine_prediction_t p=spine_predict(features);
  if(fwrite(&p.class_id,sizeof(int32_t),1,stdout)!=1)return 4;
  fwrite(&p.vote,sizeof(float),1,stdout);fwrite(features,sizeof(features),1,stdout);
 }
 return 0;
}
