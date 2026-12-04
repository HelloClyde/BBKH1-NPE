/* H1 host settings. Two checksummed banks beside each game preserve the last
 * valid settings when a write is short, interrupted, or rejected by the OS.
 * NPE resources, upstream game rules and .npes saves are never changed. */
#include "preferences.h"
static const SDL_Keycode settings_default_keys[SETTINGS_KEYS]={SDLK_UP,SDLK_DOWN,
    SDLK_LEFT,SDLK_RIGHT,SDLK_RETURN,SDLK_F4,SDLK_SPACE,SDLK_u,SDLK_p,SDLK_n,SDLK_j,SDLK_l};
static NpeSettings settings;
static int settings_loaded,settings_last_saved,settings_bank=-1;
static uint32_t settings_generation;
typedef struct { uint32_t magic,version,generation;NpeSettings value;uint32_t checksum; } H1SettingsRecord;
static void settings_defaults(NpeSettings *value){
    memset(value,0,sizeof(*value));value->volume=100;value->walk_speed=NPE_WALK_SPEED_NORMAL;
    memcpy(value->keys,settings_default_keys,sizeof(value->keys));
    for(unsigned i=0;i<SETTINGS_BUTTONS;++i)value->buttons[i]=(Uint8)i;
}
static int settings_view_valid(unsigned rows,unsigned cols){
    return (!rows&&!cols)||(rows>=7&&rows<=40&&cols>=15&&cols<=60);
}
static int settings_walk_speed_valid(unsigned speed){return speed==100||speed==150||speed==200;}
static int settings_valid(const NpeSettings *value){
    if(value->volume>100||value->sound_muted>1||!settings_view_valid(value->rows,value->cols)||
       !settings_walk_speed_valid(value->walk_speed))return 0;
    for(unsigned i=0;i<SETTINGS_KEYS;++i){
        SDL_Keycode key=value->keys[i];
        if(!*SDL_GetKeyName(key)||key==SDLK_ESCAPE||key==SDLK_F10)return 0;
        for(unsigned j=0;j<i;++j)if(key==value->keys[j])return 0;
    }
    return 1;
}
static uint32_t settings_checksum(const H1SettingsRecord *record){
    const uint8_t *p=(const uint8_t *)record;uint32_t hash=2166136261u;
    for(size_t i=0;i<offsetof(H1SettingsRecord,checksum);++i)hash=(hash^p[i])*16777619u;
    return hash;
}
static int settings_record_valid(const H1SettingsRecord *record){
    return record->magic==0x31434648u&&record->version==1&&
        record->checksum==settings_checksum(record)&&settings_valid(&record->value);
}
static int settings_record_read(unsigned bank,H1SettingsRecord *record){
    char path[288];snprintf(path,sizeof path,"%s.h1cfg%u",h1_npe_game_path,bank);
    FILE *f=fopen(path,"rb");if(!f)return 0;
    int ok=fread(record,1,sizeof(*record),f)==sizeof(*record)&&fgetc(f)==EOF;
    if(fclose(f))ok=0;
    return ok&&settings_record_valid(record);
}
static void settings_load(void){
    if(settings_loaded&&h1_npe_preferences==&settings)return;
    settings_defaults(&settings);settings_bank=-1;settings_generation=0;settings_loaded=1;
    H1SettingsRecord record;
    for(unsigned i=0;i<2;++i)if(settings_record_read(i,&record)&&
        (settings_bank<0||(int32_t)(record.generation-settings_generation)>0)){
        settings=record.value;settings_bank=(int)i;settings_generation=record.generation;
    }
    h1_npe_preferences=&settings;h1_npe_apply_preferences(&settings);
}
static int settings_save(const NpeSettings *value){
    if(!settings_valid(value)||!h1_npe_game_path[0])return -1;
    H1SettingsRecord record;memset(&record,0,sizeof record);
    record.magic=0x31434648u;record.version=1;record.generation=settings_generation+1;
    record.value=*value;record.checksum=settings_checksum(&record);
    unsigned bank=settings_bank==0?1:0;char path[288];
    snprintf(path,sizeof path,"%s.h1cfg%u",h1_npe_game_path,bank);
    FILE *f=fopen(path,"wb");if(!f)return -1;
    int ok=fwrite(&record,1,sizeof record,f)==sizeof record;
    if(fclose(f))ok=0;
    H1SettingsRecord readback;
    if(!ok||!settings_record_read(bank,&readback)||memcmp(&record,&readback,sizeof record))return -1;
    settings_generation=record.generation;settings_bank=(int)bank;return 0;
}
static void settings_bind_key(NpeSettings *value,unsigned action,SDL_Keycode key){
    SDL_Keycode old=value->keys[action];
    for(unsigned i=0;i<SETTINGS_KEYS;++i)if(value->keys[i]==key)value->keys[i]=old;
    value->keys[action]=key;
}
static SDL_Keycode settings_keyboard(SDL_Keycode key,unsigned mode){
    if(!settings_loaded||mode==8)return key;
    for(unsigned i=0;i<SETTINGS_KEYS;++i)if(settings.keys[i]==key)return settings_default_keys[i];
    for(unsigned i=0;i<SETTINGS_KEYS;++i)if(settings_default_keys[i]==key)return SDLK_UNKNOWN;
    return key;
}
static Uint8 settings_pad_button(Uint8 button){return button;}
