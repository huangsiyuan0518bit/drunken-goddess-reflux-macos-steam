/* Read-only Steam achievement diagnostics. No achievement mutation APIs are used. */
#include <dlfcn.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static void quoted(FILE *f,const char *s) {
    fputc('"',f);
    for (;s&&*s;s++) {if (*s=='"'||*s=='\\')fputc('\\',f); if ((unsigned char)*s>=32)fputc(*s,f);}
    fputc('"',f);
}
int main(int argc,char **argv) {
    if (argc!=2)return 2;
    FILE *f=fopen(argv[1],"w");if (!f)return 3;
    setenv("SteamAppId","4150720",1);setenv("SteamGameId","4150720",1);
    const char *home=getenv("HOME");char libpath[4096];
    snprintf(libpath,sizeof(libpath),"%s/Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS/Frameworks/Steam Helper.app/Contents/MacOS/libsteam_api.dylib",home);
    void *lib=dlopen(libpath,RTLD_NOW|RTLD_LOCAL);
    if(!lib){fprintf(f,"{\"error\":\"libsteam_api load failed\"}\n");fclose(f);return 4;}
    int (*init)(char*)=dlsym(lib,"SteamAPI_InitFlat");
    void (*shutdown_api)(void)=dlsym(lib,"SteamAPI_Shutdown");
    void (*callbacks)(void)=dlsym(lib,"SteamAPI_RunCallbacks");
    void *(*get_stats)(void)=dlsym(lib,"SteamAPI_SteamUserStats_v013");
    uint32_t (*num)(void*)=dlsym(lib,"SteamAPI_ISteamUserStats_GetNumAchievements");
    const char *(*name)(void*,uint32_t)=dlsym(lib,"SteamAPI_ISteamUserStats_GetAchievementName");
    bool (*state)(void*,const char*,bool*,uint32_t*)=dlsym(lib,"SteamAPI_ISteamUserStats_GetAchievementAndUnlockTime");
    if(!init||!shutdown_api||!callbacks||!get_stats||!num||!name||!state){fprintf(f,"{\"error\":\"missing read-only SDK exports\"}\n");fclose(f);return 5;}
    char error[1024]={0};int result=init(error);
    fprintf(f,"{\"initResult\":%d,\"initMessage\":",result);quoted(f,error);
    if(result){fprintf(f,"}\n");fclose(f);return 6;}
    void *stats=get_stats();
    for(int i=0;i<30;i++){callbacks();usleep(100000);}
    uint32_t count=num(stats);fprintf(f,",\"count\":%u,\"achievements\":[",count);
    if(count>10000){fprintf(f,"]}\n");shutdown_api();fclose(f);return 7;}
    for(uint32_t i=0;i<count;i++){
        const char *n=name(stats,i);bool unlocked=false;uint32_t when=0;
        bool ok=n&&state(stats,n,&unlocked,&when);
        if(i)fputc(',',f);fprintf(f,"{\"id\":");quoted(f,n?n:"");
        fprintf(f,",\"readOK\":%s,\"unlocked\":%s,\"unlockTime\":%u}",ok?"true":"false",unlocked?"true":"false",when);
    }
    fprintf(f,"]}\n");fclose(f);shutdown_api();return 0;
}
