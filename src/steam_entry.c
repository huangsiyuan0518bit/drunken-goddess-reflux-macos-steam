/* Native Steam launch entry, reusing the installed MacLauncher backend and prefix. */
#include "local_config.h"
#include <errno.h>
#include <libgen.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
#include <mach-o/dyld.h>

static volatile sig_atomic_t game_pid=0;
static void stop(int sig){if(game_pid>0)kill(game_pid,sig);}
static int wait_child(pid_t pid){int s=0;while(waitpid(pid,&s,0)<0){if(errno!=EINTR)return 1;}return WIFEXITED(s)?WEXITSTATUS(s):128+WTERMSIG(s);}
static void probe(const char *binary,const char *output){pid_t p=fork();if(p==0){execl(binary,binary,output,(char*)NULL);_exit(127);}if(p>0)wait_child(p);}
int main(void){
    const char *base=SUPPORT_DIR;
    char log[4096];snprintf(log,sizeof(log),"%s/launcher.log",base);
    freopen(log,"a",stdout);freopen(log,"a",stderr);setvbuf(stdout,NULL,_IOLBF,0);
    setenv("SteamAppId","4150720",1);setenv("SteamGameId","4150720",1);
    char exe[4096];uint32_t len=sizeof(exe);if(_NSGetExecutablePath(exe,&len)!=0)return 2;
    char resolved[4096];if(!realpath(exe,resolved))return 3;
    char binary_dir[4096];snprintf(binary_dir,sizeof(binary_dir),"%s",dirname(resolved));
    char probe_path[4096];snprintf(probe_path,sizeof(probe_path),"%s/SteamStatsProbe",binary_dir);
    char result[4096];
    signal(SIGTERM,stop);signal(SIGINT,stop);
    pid_t child=fork();
    if(child==0){
        setenv("ELECTRON_RUN_AS_NODE","1",1);
        execl(MACLAUNCHER_BINARY,"MacLauncher",
        MACLAUNCHER_CLI,
        "--game",GAME_EXE,
        "--user-data",MACLAUNCHER_USER_DATA,"--offline","--wait",(char*)NULL);
        perror("MacLauncher launch");_exit(127);
    }
    if(child<0)return 4;game_pid=child;printf("MacLauncher backend started, pid=%d\n",child);
    int status=wait_child(child);
    game_pid=0;printf("MacLauncher backend exited, status=%d\n",status);
    snprintf(result,sizeof(result),"%s/achievements-after.json",base);probe(probe_path,result);
    return status;
}
