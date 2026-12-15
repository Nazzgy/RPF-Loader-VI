// Optional developer-only Kerosene API 1.2 test. No menu entries or aliases.
#include <windows.h>
#include "kerosene_addon.h"
#include <cstdio>
#include <cmath>
static const KeroseneApiV1* api;
static bool done;
static void check(void*) {
 auto c=api->context;
 auto read=reinterpret_cast<size_t(*)(uint64_t,void*,size_t)>(GetProcAddress(GetModuleHandleW(L"RpfLoaderVI.asi"),"RpfVIRead"));
 wchar_t mode[2]{};
 const bool control=GetEnvironmentVariableW(L"BTVI_FRAGMENT_CONTROL",mode,2)==1&&mode[0]==L'1';
 auto orig=api->model_key(c,"picador"), copy=api->model_key(c,control?"picador_hi":"btvipic");
 auto size=read?read(api->model_key(c,"btvipic"),nullptr,0):0;
 auto hi=read?read(api->model_key(c,"btvipic_hi"),nullptr,0):0;
 auto mid=read?read(api->model_key(c,"btvipic_mid"),nullptr,0):0;
 int donor=api->model_kind(c,orig), candidate=api->model_kind(c,copy);
 char text[400];
 sprintf_s(text,"BTVI donor=%016llX kind=%d copy=%016llX kind=%d bytes=%zu/%zu/%zu mode=%s",orig,donor,copy,candidate,size,mid,hi,control?"fragment-control":"btvipic");
 api->log(c,KEROSENE_LOG_INFO,text);
 auto runtime=GetModuleHandleW(L"ViceHook.dll");
 auto begin=(void(*)(uint64_t))GetProcAddress(runtime,"nativeInit");
 auto arg=(void(*)(uint64_t))GetProcAddress(runtime,"nativePush64");
 auto invoke=(uint64_t*(*)())GetProcAddress(runtime,"nativeCall");
 auto available=(BOOL(*)(uint64_t))GetProcAddress(runtime,"nativeExists");
 if(begin&&arg&&invoke&&available&&available(0x2FAB58182347222AULL)&&donor==1) {
   alignas(16) float lo[8]{},up[8]{};
   begin(0x2FAB58182347222AULL);arg(orig);arg((uint64_t)lo);arg((uint64_t)up);invoke();
   sprintf_s(text,"BTVI donor bounds %.6f %.6f %.6f to %.6f %.6f %.6f",lo[0],lo[1],lo[2],up[0],up[1],up[2]);
   api->log(c,KEROSENE_LOG_INFO,text);
 }
 float a[4]{};
 if(size!=714768||hi!=7152944||mid!=6327904||donor!=1||orig==copy||api->get_player_position(c,a)!=0)return;
 // A fragment can pass the native vehicle checks while lacking a usable assembly.
 // Keep that diagnostic read-only even when the game reports vehicle kind 1.
 if(control || copy!=0x057143E075F87F7AULL || candidate!=KEROSENE_ENTITY_VEHICLE){
   api->log(c,KEROSENE_LOG_INFO,"BTVI refused spawn: diagnostic fragment or unknown candidate");
   return;
 }
 uint64_t handle[2]{};
 auto result=api->spawn_vehicle(c,copy,a[0]-7.0f*sinf(a[3]),a[1]+7.0f*cosf(a[3]),a[2],a[3],handle);
 sprintf_s(text,"BTVI spawn result=%d created=%d",result,int(handle[0]||handle[1]));
 api->log(c,KEROSENE_LOG_INFO,text);
 if(result!=KEROSENE_OK||!(handle[0]||handle[1]))return;
 if(!begin||!arg||!invoke||!available||!available(0x6DEF2C9A2589560Cull))return;
 begin(0x6DEF2C9A2589560Cull);arg(handle[0]);arg(handle[1]);
 auto cells=invoke();
 auto actual=cells?cells[0]:0;
 sprintf_s(text,"BTVI GET_ENTITY_MODEL=%016llX matches_request=%d is_btvipic=%d",actual,int(actual==copy),int(actual==0x057143E075F87F7AULL));
 api->log(c,KEROSENE_LOG_INFO,text);
}
static void tick(void*,double dt){
 static double time=0;
 wchar_t enabled[2]{};
 if(done||GetEnvironmentVariableW(L"BTVI_TRIAL",enabled,2)!=1||enabled[0]!=L'1')return;
 time+=dt;
 if(time<4)return;
 float a[4]{};
 if(api->get_player_position(api->context,a)!=0)return;
 done=api->post_job(api->context,"BTVI check",check,nullptr)==0;
}
extern "C" {
KEROSENE_EXPORT int32_t kerosene_addon_info(KeroseneAddonInfoV1* o){
 o->abi_major=1;o->abi_minor=2;
 strcpy_s(o->id,"btvi.clonecheck");strcpy_s(o->name,"BTVI Clone Check");strcpy_s(o->version,"0.1");
 return 0;
}
KEROSENE_EXPORT int32_t kerosene_addon_init(const KeroseneApiV1* a){
 if(a->abi_major!=1||!KEROSENE_API_HAS(a,get_player_position))return KEROSENE_UNSUPPORTED_ABI;
 api=a;done=false;api->log(api->context,0,"BTVI check ready");
 return a->register_tick(a->context,tick,nullptr);
}
KEROSENE_EXPORT void kerosene_addon_shutdown(){api=nullptr;}
}
