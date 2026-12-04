/* The SDK's historical tick_80hz name is not a frequency guarantee.
 * Physical H1 V1.41 measured 40 Hz. RTC edges also accommodate an 80-Hz
 * emulator/firmware clock without changing already elapsed milliseconds. */
#include "clock_h1.h"
#include "h1_sdk.h"
extern uint32_t h1_wall_clock(void);
uint32_t h1_npe_clock_hz=40;
static uint32_t last_tick,milliseconds,remainder,last_second,anchor_second,anchor_tick;
static int initialized,anchor_valid;
void h1_npe_clock_reset(void){
    h1_npe_clock_hz=40;initialized=anchor_valid=0;last_second=0;
}
uint32_t h1_npe_raw_ms(void){
    uint32_t tick=h1_raw_tick_80hz();
    if(!initialized){
        uint64_t scaled=(uint64_t)tick*1000u;
        milliseconds=(uint32_t)(scaled/h1_npe_clock_hz);remainder=(uint32_t)(scaled%h1_npe_clock_hz);
        initialized=1;last_tick=tick;last_second=h1_wall_clock();return milliseconds;
    }
    uint32_t delta=tick-last_tick;
    if(!delta)return milliseconds;
    uint64_t scaled=(uint64_t)delta*1000u+remainder;
    milliseconds+=(uint32_t)(scaled/h1_npe_clock_hz);remainder=(uint32_t)(scaled%h1_npe_clock_hz);last_tick=tick;
    uint32_t second=h1_wall_clock();
    if(second&&second!=last_second){
        if(last_second&&second==last_second+1u){
            if(anchor_valid&&second==anchor_second+1u){
                unsigned measured=tick-anchor_tick,next=0;
                if(measured>=36&&measured<=44)next=40;
                else if(measured>=72&&measured<=88)next=80;
                if(next&&next!=h1_npe_clock_hz){
                    remainder=(uint32_t)((uint64_t)remainder*next/h1_npe_clock_hz);
                    h1_npe_clock_hz=next;
                }
            }
            anchor_tick=tick;anchor_second=second;anchor_valid=1;
        }else anchor_valid=0; /* Ignore wall-clock edits or missing samples. */
        last_second=second;
    }
    return milliseconds;
}
