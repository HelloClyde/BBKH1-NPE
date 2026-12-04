/* All settings screens share the pause clock/audio state and native LCD. */
static int settings_panel_active,settings_cursor,settings_capture,binding_page;
static NpeSettings preferences_draft;
static const char *preferences_status;
static const char *binding_names[SETTINGS_KEYS]={"上","下","左","右","确认","返回",
    "对话","功能U","功能P","功能N","前项J","后项L"};
static int settings_panel_count(int page){return page==4?8:page==1||page==3?6:5;}
static void settings_panel_show(uint32_t *out){
    int page=settings_panel_active;char text[80];
    label(out,page==1?"更多设置 - 当前游戏":page==2?"地图视野":page==3?"行走速度":page==4?"实体按键映射":"操作与动画",24,8,0xffffff);
    int count=settings_panel_count(page);
    for(int i=0;i<count;++i){
        const char *name="";
        if(page==1){static const char *names[]={"地图视野","行走速度","实体按键映射","操作与动画","恢复默认设置","返回菜单"};name=names[i];}
        else if(page==2){
            if(i==0)name=preferences_draft.rows?"视野：扩展":"视野：原始";
            else if(i<3){snprintf(text,sizeof text,i==1?"行数：%u":"列数：%u",i==1?preferences_draft.rows:preferences_draft.cols);name=text;}
            else name=i==3?"保存返回":"取消";
        }else if(page==3){
            if(i<4){unsigned value=i==0?100:i==1?150:i==2?200:400;
                snprintf(text,sizeof text,"%s：%u%%%s",i==0?"标准":i==1?"加快":i==2?"快速":"极速",value,
                    preferences_draft.walk_speed==value?"  已选":"");name=text;
            }else name=i==4?"保存返回":"取消";
        }else if(page==5){
            if(i==0)name=preferences_draft.walk_mode?"动作：每步一帧":"动作：原版四帧";
            else if(i<3){snprintf(text,sizeof text,i==1?"连发等待：%u毫秒":"连发间隔：%u毫秒",
                i==1?preferences_draft.repeat_delay:preferences_draft.repeat_interval);name=text;}
            else name=i==3?"保存返回":"取消";
        }else if(i<6){
            unsigned action=(unsigned)(binding_page*6+i);
            snprintf(text,sizeof text,"%s：%s",binding_names[action],SDL_GetKeyName(preferences_draft.keys[action]));name=text;
        }else name=i==6?"保存返回":"取消";
        rect(out,24,40+i*25,432,23,i==settings_cursor?0x38786c:0x203c45);
        label(out,name,40,41+i*25,0xffffff);
    }
    const char *hint=preferences_status?preferences_status:settings_capture?"请按实体键；返回键取消。":
        page==4?"翻页键切换；确认后按实体键。":page==2?"左右调节；确认切换或保存。":"方向键选择，确认执行，返回取消。";
    if(!settings_capture&&(page==2||page==4||page==5)){
        rect(out,24,244,104,28,0x203c45);rect(out,352,244,104,28,0x203c45);
        label(out,page==4?"上一页":"-",48,247,0xffffff);
        label(out,page==4?"下一页":"+",375,247,0xffffff);
        label(out,preferences_status?preferences_status:page==4?"切换按键页":"左右调节",140,248,0xbfcfcf);
    }else label(out,hint,24,248,0xbfcfcf);
}
void h1_npe_apply_preferences(const NpeSettings *value){
    volume_level=(int)value->volume;sound_enabled=!value->sound_muted;
}
void h1_npe_open_settings(void){
    menu_begin();settings_panel_active=1;settings_cursor=0;settings_capture=0;preferences_status=0;
    if(h1_npe_preferences)preferences_draft=*h1_npe_preferences;
    else h1_npe_default_preferences(&preferences_draft);
    show();
}
static void settings_panel_back(void){
    if(settings_capture){settings_capture=0;preferences_status=0;show();return;}
    if(settings_panel_active==1)settings_panel_active=0;
    else {settings_panel_active=1;settings_cursor=0;}
    preferences_status=0;show();
}
static void settings_panel_save(void){
    if(h1_npe_commit_preferences(&preferences_draft))preferences_status="保存失败，请检查可用空间。";
    else {settings_panel_active=1;settings_cursor=0;preferences_status="已保存。";}
}
static void settings_panel_activate(void){
    int page=settings_panel_active,row=settings_cursor;
    if(page==1){
        if(row<4){
            if(h1_npe_preferences)preferences_draft=*h1_npe_preferences;
            preferences_draft.volume=(unsigned)volume_level;preferences_draft.sound_muted=!sound_enabled;
            settings_panel_active=row==3?5:row+2;settings_cursor=0;binding_page=0;preferences_status=0;
        }else if(row==4){h1_npe_default_preferences(&preferences_draft);settings_panel_save();}
        else settings_panel_back();
    }else if(page==2){
        if(row==0){if(preferences_draft.rows)preferences_draft.rows=preferences_draft.cols=0;
            else {preferences_draft.rows=14;preferences_draft.cols=25;}}
        else if(row==3)settings_panel_save();
        else if(row==4)settings_panel_back();
    }else if(page==3){
        if(row<4)preferences_draft.walk_speed=row==0?100:row==1?150:row==2?200:400;
        else if(row==4)settings_panel_save();else settings_panel_back();
    }else if(page==5){
        if(row==0)preferences_draft.walk_mode=!preferences_draft.walk_mode;
        else if(row==3)settings_panel_save();else if(row==4)settings_panel_back();
    }else{
        if(row<6){settings_capture=1;preferences_status=0;}
        else if(row==6)settings_panel_save();else settings_panel_back();
    }
    show();
}
static void settings_panel_key(SDL_Keycode key){
    if(settings_capture){
        if(key==SDLK_F4){settings_panel_back();return;}
        if(!*SDL_GetKeyName(key)||key==SDLK_p||key==SDLK_ESCAPE){preferences_status="此键保留，请选择其他按键。";show();return;}
        h1_npe_bind_preference(&preferences_draft,(unsigned)(binding_page*6+settings_cursor),key);
        settings_capture=0;preferences_status=0;show();return;
    }
    if(key==SDLK_F4){settings_panel_back();return;}
    if(key==SDLK_RETURN){settings_panel_activate();return;}
    if(settings_panel_active==4&&(key==SDLK_PAGEUP||key==SDLK_PAGEDOWN||key==SDLK_LEFT||key==SDLK_RIGHT)){
        binding_page=!binding_page;preferences_status=0;show();return;
    }
    if((settings_panel_active==2||settings_panel_active==5)&&(key==SDLK_LEFT||key==SDLK_RIGHT)){
        if(settings_cursor==0){settings_panel_activate();return;}
        if(settings_cursor==1||settings_cursor==2){
            unsigned *number,min,max,step;
            if(settings_panel_active==5){
                number=settings_cursor==1?&preferences_draft.repeat_delay:&preferences_draft.repeat_interval;
                min=settings_cursor==1?0:20;max=settings_cursor==1?400:200;step=settings_cursor==1?20:10;
            }else{
                if(!preferences_draft.rows){preferences_draft.rows=14;preferences_draft.cols=25;}
                number=settings_cursor==1?&preferences_draft.rows:&preferences_draft.cols;
                min=settings_cursor==1?7:15;max=settings_cursor==1?40:60;step=1;
            }
            if(key==SDLK_LEFT)*number=*number>=min+step?*number-step:min;
            if(key==SDLK_RIGHT)*number=*number+step<=max?*number+step:max;
        }
    }
    int count=settings_panel_count(settings_panel_active);
    if(key==SDLK_UP)settings_cursor=(settings_cursor+count-1)%count;
    if(key==SDLK_DOWN)settings_cursor=(settings_cursor+1)%count;
    show();
}
static int settings_panel_hit(int x,int y){
    if(x<24||x>=456||y<40)return -1;
    int row=(y-40)/25,count=settings_panel_count(settings_panel_active);
    if(row<count&&(y-40)%25<23)return row;
    /* Touch-only users can adjust numeric fields and change binding pages. */
    if(y>=244&&settings_panel_active!=1)return x<240?20:21;
    return -1;
}
static void settings_panel_touch(int hit){
    if(settings_capture){settings_panel_back();return;}
    if(hit>=20){settings_panel_key(hit==20?SDLK_LEFT:SDLK_RIGHT);return;}
    if(hit<0)return;
    settings_cursor=hit;
    if((settings_panel_active==2||settings_panel_active==5)&&(hit==1||hit==2)){show();return;}
    settings_panel_activate();
}
