#ifndef SPINE_V1_H
#define SPINE_V1_H
#include <stdint.h>
#include <stdbool.h>
void v1_init(void);
void v1_command(char *command);
void v1_sample(const int16_t raw[3][6],uint32_t ms,bool fresh);
void v1_poll(void);
#endif
