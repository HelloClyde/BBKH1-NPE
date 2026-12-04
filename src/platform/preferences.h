#ifndef H1_NPE_PREFERENCES_H
#define H1_NPE_PREFERENCES_H
#include "settings_types.h"
#define H1_LOGICAL_KEY 0x8000u
extern NpeSettings *h1_npe_preferences;
void h1_npe_apply_preferences(const NpeSettings *);
int h1_npe_commit_preferences(const NpeSettings *);
void h1_npe_default_preferences(NpeSettings *);
void h1_npe_bind_preference(NpeSettings *,unsigned,SDL_Keycode);
void h1_npe_open_settings(void);
void h1_npe_paused_key_release(SDL_Keycode);
#endif
