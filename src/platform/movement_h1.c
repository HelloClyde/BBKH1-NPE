/* Optional H1 presentation; the upstream service still owns collision,
 * exits, encounter counts, NPC movement and all story/battle dispatch. */
#include "movement_h1.h"
#include "preferences.h"
static int pose_valid;
static unsigned pose_map,pose_actor,pose_x,pose_y,pose=1;
int h1_npe_opening_active,h1_npe_opening_skipped;
int h1_npe_step_mode(void){return h1_npe_preferences&&h1_npe_preferences->walk_mode==1;}
static int pose_matches(const NpeWorld *world){
    return pose_valid&&pose_map==world->map_number&&pose_actor==world->party_ids[0]&&
        pose_x==world->x&&pose_y==world->y;
}
unsigned h1_npe_world_pose(const NpeWorld *world,unsigned native_pose){
    if(!world||!h1_npe_step_mode()||world->game_mode==19||!pose_matches(world))return native_pose;
    return pose;
}
void h1_npe_movement_reset(void){
    pose_valid=0;pose_map=pose_actor=pose_x=pose_y=0;pose=1;
    h1_npe_opening_active=h1_npe_opening_skipped=0;
}
int h1_npe_step_world(const NpeFile *file,NpeWorld *world,unsigned direction,uint8_t *pixels){
    if(!file||!world||!pixels||direction>3)return -1;
    unsigned old_map=world->map_number,old_x=world->x,old_y=world->y;
    unsigned previous=pose_matches(world)?pose:1;
    /* NULL display disables the old four-pose loop, with no change to the
       service's world/state decisions. The host redraws only the new tile. */
    int result=npe_world_step_with_display(file,world,direction,0,0,0);
    if(result<0)return result;
    if(world->map_number!=old_map){pose_valid=0;pose=1;}
    else if(world->x!=old_x||world->y!=old_y){
        pose=previous==0?2:0;pose_valid=1;pose_map=world->map_number;
        pose_actor=world->party_ids[0];pose_x=world->x;pose_y=world->y;
    }
    /* A blocked step can turn the character, but never advances its feet.
       The pose hook also keeps this frame through periodic NPC redraws. */
    return npe_render_world(file,world,pixels)<0?-1:result;
}
