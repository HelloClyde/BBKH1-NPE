#ifndef H1_NPE_CLOCK_H
#define H1_NPE_CLOCK_H
#include <stdint.h>
uint32_t h1_npe_raw_ms(void);
void h1_npe_clock_reset(void);
extern uint32_t h1_npe_clock_hz;
#endif
