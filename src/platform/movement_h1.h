#ifndef H1_NPE_MOVEMENT_H
#define H1_NPE_MOVEMENT_H
#include "npe.h"
int h1_npe_step_mode(void);
int h1_npe_step_world(const NpeFile *,NpeWorld *,unsigned,uint8_t *);
unsigned h1_npe_world_pose(const NpeWorld *,unsigned);
void h1_npe_movement_reset(void);
extern int h1_npe_opening_active,h1_npe_opening_skipped;
#endif
