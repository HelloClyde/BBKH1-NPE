/* Reuse the H1 pause surface instead of desktop windows or Android controls. */
void h1_npe_load_preferences(void){settings_load();}
void h1_npe_paused_key_release(SDL_Keycode key){
    SDL_Event event;SDL_zero(event);event.type=SDL_KEYUP;event.key.keysym.sym=key;
    event.key.keysym.scancode=SDL_GetScancodeFromKey(key);
    (void)game_input_gate_event(&event);
}
int h1_npe_commit_preferences(const NpeSettings *value){
    settings_load();if(settings_save(value))return -1;
    settings=*value;game_view_map=0;game_view_text.valid=0;
    h1_npe_apply_preferences(&settings);return 0;
}
void h1_npe_default_preferences(NpeSettings *value){settings_defaults(value);}
void h1_npe_bind_preference(NpeSettings *value,unsigned action,SDL_Keycode key){
    if(action<SETTINGS_KEYS)settings_bind_key(value,action,key);
}
static void show_settings_page(unsigned page){
    (void)page;settings_load();h1_npe_open_settings();game_input_fence();
}
static void show_settings(void){show_settings_page(0);}
