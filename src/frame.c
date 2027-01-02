// The way from src/frame.blood to the frame that tools/ui/berth_frame.c gives Blood's `ui`. That is only there in the
// copy of `ui` that tools/blood-local.sh makes: without it nobody answers, and the desktop draws the frame.
#include <stdint.h>

#ifdef __linux__
extern uint32_t blood_ui_berth_frame(uint32_t what) __attribute__((weak));
uint32_t berth_frame(uint32_t what);
uint32_t berth_frame(uint32_t what) { return blood_ui_berth_frame ? blood_ui_berth_frame(what) : 0u; }
#else
uint32_t berth_frame(uint32_t what);
uint32_t berth_frame(uint32_t what) { (void)what; return 0u; }
#endif
