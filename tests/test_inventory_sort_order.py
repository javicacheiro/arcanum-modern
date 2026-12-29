#!/usr/bin/env python3
"""Sort inventories by size, weight, value and type with the production packer."""
from pathlib import Path
import os, shlex, subprocess, tempfile
root = Path(__file__).resolve().parents[1]
source = (root / 'source/src/game/item.c').read_text()
header = (root / 'source/src/game/item.h').read_text()
def cut(text, start, end):
    begin = text.index(start)
    return text[begin:text.index(end, begin) + len(end)]
code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define SDL_arraysize(a) (sizeof(a)/sizeof((a)[0]))
#define IS_WEAR_INV_LOC(x) ((x) >= 1000 && (x) <= 1008)
#define IS_HOTKEY_INV_LOC(x) ((x) >= 2000 && (x) <= 2009)
enum {OBJ_TYPE_CONTAINER=2,OBJ_TYPE_WEAPON=5,OBJ_TYPE_AMMO,OBJ_TYPE_ARMOR,OBJ_TYPE_GOLD,OBJ_TYPE_FOOD,
 OBJ_TYPE_SCROLL,OBJ_TYPE_KEY,OBJ_TYPE_KEY_RING,OBJ_TYPE_WRITTEN,OBJ_TYPE_GENERIC,OBJ_TYPE_PC};
enum {OBJ_F_TYPE,OBJ_F_CONTAINER_INVENTORY_NUM,OBJ_F_CONTAINER_INVENTORY_LIST_IDX,OBJ_F_CRITTER_INVENTORY_NUM,
 OBJ_F_CRITTER_INVENTORY_LIST_IDX,OBJ_F_ITEM_INV_LOCATION,QUANTITY};
typedef struct {int type,w,h,weight,worth,quantity,loc;} Item;
static Item items_data[200];
static int item_count,parent_type=OBJ_TYPE_PC,updates;
#define PARENT 1000
static int obj_field_int32_get(int64_t o,int f){
 if(o==PARENT)return f==OBJ_F_TYPE?parent_type:item_count;
 return f==OBJ_F_TYPE?items_data[o].type:items_data[o].quantity;
}
static int64_t obj_arrayfield_handle_get(int64_t o,int f,int i){(void)o;(void)f;return i;}
static void obj_field_int32_set(int64_t o,int f,int v){assert(f==OBJ_F_ITEM_INV_LOCATION);items_data[o].loc=v;}
static int item_inventory_location_get(int64_t o){return items_data[o].loc;}
static void item_inv_icon_size(int64_t o,int* w,int* h){*w=items_data[o].w;*h=items_data[o].h;}
static int sub_462410(int64_t o,int* f){if(!items_data[o].quantity)return -1;*f=QUANTITY;return 1;}
static int item_weight(int64_t o,int64_t p){assert(p==PARENT);
 return items_data[o].quantity?items_data[o].weight*items_data[o].quantity/4:items_data[o].weight;}
static int item_worth(int64_t o){return items_data[o].worth;}
static int item_gold_get(int64_t o){return items_data[o].quantity;}
static void mp_ui_update_inven(int64_t o){assert(o==PARENT);updates++;}
static void item_inventory_slots_set(int64_t o,int loc,int* slots,int v){
 for(int y=0;y<items_data[o].h;y++)for(int x=0;x<items_data[o].w;x++){assert(!slots[loc+x+y*10]);slots[loc+x+y*10]=v;}}
static int find_free_inv_loc_horizontal(int64_t,int64_t,int*);
static int find_free_inv_loc_vertical(int64_t,int64_t,int*);
""" + cut(header, 'typedef enum ItemSortOrder {', '} ItemSortOrder;\n') \
  + 'void item_sort_inventory(int64_t,ItemSortOrder,bool);\n' \
  + cut(source, 'static int item_sort_type_rank', '    mp_ui_update_inven(parent_obj);\n}\n') \
  + 'static ' + cut(source, 'int find_free_inv_loc_horizontal(int64_t item_obj, int64_t parent_obj, int* slots)\n{', '\n}\n') \
  + 'static ' + cut(source, 'int find_free_inv_loc_vertical(int64_t item_obj, int64_t parent_obj, int* slots)\n{', '\n}\n') + r"""
static void reset(void){
 static const Item fixture[]={
  {OBJ_TYPE_GENERIC,1,1,10,500,0,90},{OBJ_TYPE_WEAPON,1,1,60,20,0,91},{OBJ_TYPE_ARMOR,1,1,300,80,0,92},
  {OBJ_TYPE_AMMO,1,1,4,3,400,93},{OBJ_TYPE_FOOD,1,1,5,30,0,94},{OBJ_TYPE_GOLD,1,1,0,2,90,95},
  {OBJ_TYPE_WEAPON,1,1,900,9000,0,1004},{OBJ_TYPE_FOOD,1,1,1,9999,0,2003}};
 memcpy(items_data,fixture,sizeof(fixture));item_count=8;updates=0;
}
static void order(const char* expected){
 char got[16]="......";
 for(int i=0;i<6;i++){assert(items_data[i].loc>=0&&items_data[i].loc<6);got[items_data[i].loc]='0'+i;}
 if(strcmp(got,expected)){fprintf(stderr,"%s != %s\n",got,expected);assert(0);}
 assert(items_data[6].loc==1004 && items_data[7].loc==2003 && updates==1); /* Equipment and hotkeys stay. */
}
int main(void){
 reset();item_sort_inventory(PARENT,ITEM_SORT_WEIGHT,false);order("321045"); /* Whole stacks. */
 item_sort_inventory(PARENT,ITEM_SORT_WEIGHT,false);updates=1;order("321045"); /* Repeating is stable. */
 reset();item_sort_inventory(PARENT,ITEM_SORT_VALUE,false);order("305241");
 reset();item_sort_inventory(PARENT,ITEM_SORT_TYPE,false);order("132450");
 /* The original entry point still packs by size alone. */
 reset();items_data[4].h=2;item_arrange_inventory(PARENT,false);assert(items_data[4].loc==0);
 reset();items_data[4].h=2;item_sort_inventory(PARENT,ITEM_SORT_TYPE,false);assert(items_data[1].loc==0);
 reset();items_data[0].w=2;item_arrange_inventory(PARENT,true);assert(items_data[0].loc==0 && items_data[1].loc%10==0);
 /* A full backpack: heavy small items first would strand the large ones. */
 item_count=0;
 for(int i=0;i<10;i++)items_data[item_count++]=(Item){OBJ_TYPE_GENERIC,1,1,100,1,0,0};
 for(int i=0;i<5;i++)items_data[item_count++]=(Item){OBJ_TYPE_ARMOR,2,11,1,1,0,0};
 int slots[960]={0};updates=0;
 items_data[0].h=2;for(int i=1;i<10;i++)items_data[i].h=1;
 items_data[14].h=10;
 item_sort_inventory(PARENT,ITEM_SORT_WEIGHT,false);
 assert(updates==1);
 for(int i=0;i<item_count;i++)item_inventory_slots_set(i,items_data[i].loc,slots,1); /* No overlaps. */
 /* If nothing fits, the current layout is kept. */
 for(int i=10;i<15;i++){items_data[i].h=12;items_data[i].loc=7;}
 updates=0;item_sort_inventory(PARENT,ITEM_SORT_VALUE,false);assert(updates==0 && items_data[12].loc==7);
 item_count=0;item_sort_inventory(PARENT,ITEM_SORT_TYPE,false);assert(updates==0);
 puts("PASS: inventory sorting by size, weight, value and type");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / 'test.c').write_text(code)
    exe = Path(tmp) / 'test'
    subprocess.run(shlex.split(os.environ.get('CC', 'cc')) + ['-std=c17', '-Wall', '-Wextra', '-Werror', str(Path(tmp) / 'test.c'), '-o', str(exe)], check=True)
    subprocess.run([exe], check=True)
