#include <filesystem>
#include <string>
#include <vector>
#include <fstream>
#include <stdexcept>
#include <cstdarg>
#include <cstring>
#include <chrono>
extern "C" {
#include "game/modern_world_updates_internal.h"
RwPackage* rw_packages=nullptr;unsigned rw_package_count=0;bool rw_active=false,rw_applying=false;int fail_copy=0;
static bool block_archive,block_ledger,block_metadata,block_rescue;
static char last_error[512];
void rw_error(const char* format,...){va_list args;va_start(args,format);vsnprintf(last_error,sizeof(last_error),format,args);va_end(args);}
// This harness exercises ledger checksum use; cryptographic SHA-256 is supplied by the native core.
void rw_sha256(const void* raw,size_t n,uint8_t digest[32]){const auto bytes=static_cast<const uint8_t*>(raw);uint64_t hash=1469598103934665603ull;for(size_t i=0;i<n;i++)hash=(hash^bytes[i])*1099511628211ull;for(int i=0;i<32;i++)digest[i]=uint8_t(hash>>(8*(i%8)));}
static const RwPackage* earlier_package=nullptr;
bool rw_package_read(const char* directory,RwPackage* out){if(!earlier_package||strcmp(directory,earlier_package->directory))return false;*out=*earlier_package;return true;}void rw_package_free(RwPackage*){}
bool rw_codec_read(const char* directory,RwPackage* out,char*,size_t){return rw_package_read(directory,out);}void rw_codec_free(RwPackage*){}
static int fail_remove;
bool tig_file_exists(const char* p,void*){return std::filesystem::exists(p);}bool tig_file_is_directory(const char* p){return std::filesystem::is_directory(p);}
bool tig_file_mkdir(const char* p){std::error_code ec;return std::filesystem::create_directory(p,ec)||std::filesystem::is_directory(p);}bool tig_file_rmdir(const char* p){std::error_code ec;return std::filesystem::remove(p,ec);}
TigFile* tig_file_fopen(const char* p,const char* mode){
    if (block_ledger && !strcmp(mode,"w+b")) return nullptr;
    if (block_archive && !strcmp(mode,"wb") && strstr(p,"/Save/Slot0001.tfaf")) return nullptr;
    if(!strcmp(mode,"wb")&&!strstr(p,"publish.tmp")&&fail_copy>0&&!--fail_copy)return nullptr;return fopen(p,mode);}
int tig_file_remove(const char* p){
    if(fail_remove&&strstr(p,"runtime.rwp"))return 1;
    if (block_metadata && strstr(p,"/Save/Slot0001New name.gsi")) return 1;
    std::error_code ec;return std::filesystem::remove(p,ec)?0:1;}int tig_file_rename(const char* a,const char* b){
    if (block_rescue && strstr(b,"/Save/SlotR") && strstr(b,".gsi")) return 1;
    std::error_code ec;std::filesystem::rename(a,b,ec);return ec?1:0;}
void tig_file_list_create(TigFileList* list,const char* pattern){std::filesystem::path p(pattern);auto prefix=p.filename().string();prefix.resize(prefix.find('*'));std::vector<std::string> names;std::error_code ec;if(std::filesystem::exists(p.parent_path()))for(auto& e:std::filesystem::directory_iterator(p.parent_path(),ec))if(e.path().filename().string().rfind(prefix,0)==0)names.push_back(e.path().filename().string());list->count=unsigned(names.size());list->entries=static_cast<TigFileEntry*>(calloc(names.size()?names.size():1,sizeof(TigFileEntry)));for(size_t i=0;i<names.size();i++)strcpy(list->entries[i].path,("Arcanum\\Save\\"+names[i]).c_str());}
void tig_file_list_destroy(TigFileList* list){free(list->entries);list->entries=nullptr;list->count=0;}
int tig_file_filelength(TigFile* f){auto pos=ftell(f);fseek(f,0,SEEK_END);auto n=ftell(f);fseek(f,pos,SEEK_SET);return int(n);}
}
namespace fs=std::filesystem;
static void check(bool condition,const char* why){if(!condition)throw std::runtime_error(std::string(why)+": "+last_error);}
static void write(const fs::path& p,const std::string& bytes){fs::create_directories(p.parent_path());std::ofstream f(p,std::ios::binary);f<<bytes;check(bool(f),"fixture write failed");}
static std::string read(const fs::path& p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
int main(){auto root=fs::temp_directory_path()/("world-update-state-"+std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));fs::create_directories(root/"Save/Current");try{
    rw_state_set_directory(root.string().c_str());RwOperation operations[2]{};strcpy(operations[0].id,"add-decor");memset(operations[0].digest,1,32);strcpy(operations[1].id,"move-chest");memset(operations[1].digest,2,32);RwResource resource{};strcpy(resource.path,"objects/decor.mob");memset(resource.digest,3,32);RwPackage package{};strcpy(package.id,"test.world");strcpy(package.module,"Arcanum");package.revision=1;memset(package.digest,4,32);package.operation_count=1;package.operations=operations;package.resource_count=1;package.resources=&resource;rw_packages=&package;rw_package_count=1;
    check(rw_state_load("Slot0001"),"old save without ledger rejected");check(rw_state_validate_packages(),"first package validation failed");check(rw_state_record(&package,&operations[0],RW_APPLIED,"fixture"),"record failed");check(rw_state_roof_put("arcanum1",123,7,0xA0000000),"roof put failed");check(rw_state_save(),"save ledger failed");check(rw_state_load("Slot0001")&&rw_state_validate_packages(),"reopen ledger failed");check(rw_state_outcome(&package,&operations[0])==RW_APPLIED,"completed add lost");uint32_t roof=0;check(rw_state_roof_get("arcanum1",123,7,&roof)&&roof==0xA0000000,"roof cell lost");
    package.revision=3;package.operation_count=2;memset(package.digest,5,32);check(rw_state_validate_packages(),"skipped cumulative revision rejected");check(rw_state_outcome(&package,&operations[1])==RW_PENDING,"new operation unexpectedly completed");operations[0].digest[0]^=1;check(!rw_state_validate_packages(),"changed published operation accepted");operations[0].digest[0]^=1;package.revision=1;check(!rw_state_validate_packages(),"package downgrade accepted");package.revision=3;resource.digest[0]^=1;check(!rw_state_validate_packages(),"changed published resource accepted");resource.digest[0]^=1;check(rw_state_save(),"save upgraded ledger failed");rw_package_count=0;check(!rw_state_validate_packages(),"missing required package accepted");rw_package_count=1;
    auto ledger=root/"Save/Current/renaissance-world.sav";auto bytes=read(ledger);bytes[12]^=1;write(ledger,bytes);check(!rw_state_load("Slot0001"),"corrupt ledger accepted");
    // Publication succeeds, overwrites only this slot and removes old GSI names.
    write(root/"Save/Slot0001.tfaf","old-data");write(root/"Save/Slot0001.tfai","old-index");write(root/"Save/Slot0001.bmp","old-picture");write(root/"Save/Slot0001Old name.gsi","old-meta");write(root/"Save/Slot0002.tfaf","untouched");char stage[9];check(rw_save_stage(stage),"stage allocation failed");for(auto ext:{".tfaf",".tfai",".bmp","New name.gsi"})write(root/"Save"/(std::string(stage)+ext),std::string("new-")+ext);check(rw_save_publish(stage,"Slot0001","New name"),"publication failed");check(read(root/"Save/Slot0001.tfaf")=="new-.tfaf"&&!fs::exists(root/"Save/Slot0001Old name.gsi")&&read(root/"Save/Slot0002.tfaf")=="untouched","publication changed wrong files");
    // Four backups and the data archive copy succeed; the index copy then fails.
    check(rw_save_stage(stage),"second stage failed");for(auto ext:{".tfaf",".tfai",".bmp","Broken.gsi"})write(root/"Save"/(std::string(stage)+ext),"bad-replacement");fail_copy=6;check(!rw_save_publish(stage,"Slot0001","Broken"),"injected copy failure ignored");check(read(root/"Save/Slot0001.tfaf")=="new-.tfaf"&&read(root/"Save/Slot0001New name.gsi")=="new-New name.gsi"&&!fs::exists(root/"Save/Slot0001Broken.gsi"),"previous save was not restored");check(rw_save_recover(),"recovery not idempotent");
    last_error[0]=0;
    block_ledger=true;
    check(!rw_state_save() && rw_save_error()[0] && !last_error[0],"ledger failure disabled later saves");
    block_ledger=false;
    check(rw_state_save() && !rw_save_error()[0],"ledger retry failed");
    block_archive=true;
    check(!rw_save_publish(stage,"Slot0001","Broken") && !last_error[0],"locked archive bypassed or poisoned world");
    check(!fs::exists(root/"Save/WorldUpdates/publish.pending"),"rollback blocked on untouched file");
    block_archive=false;
    block_metadata=true;
    check(!rw_save_publish(stage,"Slot0001","Broken") && rw_save_recover(),"metadata lock left pending journal");
    block_metadata=false;
    write(root/"Save/SlotR000.tfai","reserved");
    char recovered[9];
    block_rescue=true;
    check(!rw_save_rescue(stage,"Slot0001","Broken",recovered) && !recovered[0],"partial rescue reported success");
    check(!fs::exists(root/"Save/SlotR001.tfaf") && !fs::exists(root/"Save/SlotR001SlotR001.gsi"),"partial rescue visible");
    block_rescue=false;
    check(rw_save_rescue(stage,"Slot0001","Broken",recovered) && !strcmp(recovered,"SlotR001"),"rescue failed or overwrote occupied slot");
    check(read(root/"Save/SlotR000.tfai")=="reserved" && read(root/"Save/Slot0001.tfaf")=="new-.tfaf","original changed during rescue");
    for(auto ext:{".tfaf",".tfai",".bmp","SlotR001.gsi"})
        check(read(root/"Save"/(std::string(recovered)+ext))=="bad-replacement","rescue content mismatch");
    check(!rw_save_rescue(stage,"Slot0001","Broken",recovered) && !recovered[0],"missing stage accepted");
    check(rw_save_stage(stage),"next stage unavailable");
    for(auto ext:{".tfaf",".tfai",".bmp","Later.gsi"})write(root/"Save"/(std::string(stage)+ext),"later");
    fail_copy=2;
    check(!rw_save_publish(stage,"Slot0001","Later") && !last_error[0],"backup failure poisoned session");
    check(rw_save_publish(stage,"Slot0003","Later") && !rw_save_error()[0],"next save blocked");
    for(auto& entry:fs::directory_iterator(root/"Save/WorldUpdates"))
        check(entry.path().filename().string().rfind("save-",0)!=0,"obsolete transaction backup retained");
    // Reconstruct an interrupted publication from disk, with no in-memory transaction.
    auto recovery=root/"Save/WorldUpdates/crash-fixture";fs::create_directories(recovery);
    std::vector<std::string> oldNames{"Slot0001.tfaf","Slot0001.tfai","Slot0001.bmp","Slot0001New name.gsi"};for(auto& name:oldNames)fs::copy_file(root/"Save"/name,recovery/name);
    std::string journal("RWTRANS",8);auto word=[&](unsigned value){for(int i=0;i<4;i++)journal.push_back(char(value>>(8*i)));};auto string=[&](const std::string& value){word(unsigned(value.size()));journal+=value;};string("crash-fixture");string("Slot0001");string("Slot0001Interrupted.gsi");word(unsigned(oldNames.size()));for(auto& name:oldNames)string(name);write(root/"Save/WorldUpdates/publish.pending",journal);
    write(root/"Save/Slot0001.tfaf","bad-.tfaf");fs::remove(root/"Save/Slot0001New name.gsi");rw_state_reset();
    block_archive=true;
    check(!rw_save_recover() && fs::exists(root/"Save/WorldUpdates/publish.pending")
        && !fs::exists(root/"Save/Slot0001New name.gsi"),"same-size damaged file accepted during rollback");
    check(!rw_save_stage(stage),"new transaction bypassed failed rollback");
    block_archive=false;
    check(rw_save_recover(),"disk-only recovery failed");check(read(root/"Save/Slot0001.tfaf")=="new-.tfaf"&&read(root/"Save/Slot0001New name.gsi")=="new-New name.gsi","restart recovery lost previous slot");
    // A conflict-only ledger is retried, so it needs a fresh loaded-slot backup.
    fs::remove(ledger);check(rw_state_load("Slot0001")&&rw_state_validate_packages(),"conflict fixture ledger failed");
    check(rw_state_record(&package,&operations[0],RW_APPLIED,"fixture")&&rw_state_record(&package,&operations[1],RW_CONFLICT,"guard differs")&&rw_state_save(),"conflict fixture save failed");
    check(rw_state_load("Slot0001")&&rw_state_validate_packages(),"conflict fixture reload failed");
    auto packageDir=root/"package";strcpy(package.directory,packageDir.string().c_str());write(packageDir/"runtime.rwp","fixture runtime");write(packageDir/resource.path,"fixture resource");
    fail_copy=1;check(!rw_state_backup("Slot0001"),"conflict retry bypassed mandatory backup failure");check(rw_state_backup("Slot0001"),"conflict retry backup failed");
    bool conflictBackup=false;for(auto& entry:fs::directory_iterator(root/"Save/WorldUpdates"))if(entry.is_directory()&&entry.path().filename().string().rfind("before-Slot0001-",0)==0&&fs::exists(entry.path()/"README.txt"))conflictBackup=read(entry.path()/"Slot0001.tfaf")=="new-.tfaf";
    check(conflictBackup,"conflict retry did not preserve actual loaded slot");
    // A repair found after load: nothing was pending at load, so the repair makes its own backup once, then reopens.
    check(rw_state_record(&package,&operations[1],RW_APPLIED,"fixture")&&rw_state_save()&&rw_state_load("Slot0001")&&rw_state_validate_packages(),"repair fixture failed");
    auto backups=[&](const std::string& slot="Slot0001"){int n=0;for(auto& entry:fs::directory_iterator(root/"Save/WorldUpdates"))if(entry.is_directory()&&entry.path().filename().string().rfind("before-"+slot+"-",0)==0&&fs::exists(entry.path()/"README.txt"))n++;return n;};
    int before=backups();check(rw_state_backup("Slot0001")&&backups()==before,"load with nothing pending made a backup");
    write(root/"Save/Slot0001.tfaf","saved again after the load");
    last_error[0]=0;fail_copy=1;check(!rw_state_backup_repair(),"repair bypassed a failed backup");check(!last_error[0],"failed repair backup would block saving");check(rw_state_backup_repair()&&backups()==before+1,"repair backup missing");
    check(rw_state_backup_repair()&&backups()==before+1,"repair backed up twice in one load");
    check(rw_state_reopen(&package,&operations[0],"repair")&&rw_state_outcome(&package,&operations[0])==RW_PENDING,"applied operation not reopened");
    check(rw_state_reopen(&package,&operations[0],"repair")&&rw_state_outcome(&package,&operations[0])==RW_PENDING,"reopening a pending operation changed it");
    operations[0].digest[0]^=1;check(!rw_state_reopen(&package,&operations[0],"repair"),"reopen accepted a changed operation");operations[0].digest[0]^=1;
    check(rw_state_record(&package,&operations[0],RW_APPLIED,"repaired")&&rw_state_outcome(&package,&operations[0])==RW_APPLIED,"reopened operation cannot complete");
    // Pending work is backed up once for the same save and packages, not at each load.
    auto slotFile=[&](const char* tail){return root/"Save"/(std::string("Slot0004")+tail);};
    auto folders=[&]{std::vector<fs::path> found;for(auto& entry:fs::directory_iterator(root/"Save/WorldUpdates"))if(entry.path().filename().string().rfind("before-Slot0004-",0)==0)found.push_back(entry.path());return found;};
    auto load=[&]{last_error[0]=0;return rw_state_load("Slot0004")&&rw_state_validate_packages()&&rw_state_backup("Slot0004");};
    const std::string original(100000,'a');fs::remove(ledger);
    write(slotFile(".tfaf"),original);write(slotFile(".tfai"),"index");write(slotFile("Start.gsi"),"meta");
    fail_copy=6;check(!load()&&last_error[0]&&backups("Slot0004")==0,"unfinished backup accepted");
    fail_copy=1;check(!load()&&last_error[0],"update allowed without a backup");
    for(int i=0;i<10;i++)check(load(),"load with pending work failed");
    check(backups("Slot0004")==1,"each load with pending work made another backup");
    check(rw_state_backup_repair()&&backups("Slot0004")==1,"repair repeated the backup of this load");
    // Any other save content gets its own backup, even with the same size.
    auto changed=original;changed.back()='b';write(slotFile(".tfaf"),changed);
    check(load()&&load()&&backups("Slot0004")==2,"changed save not backed up once");
    write(slotFile(".tfai"),"iNdex");check(load()&&load()&&backups("Slot0004")==3,"changed index not backed up once");
    fs::rename(slotFile("Start.gsi"),slotFile("Later.gsi"));check(load()&&load()&&backups("Slot0004")==4,"renamed save not backed up once");
    // The first backup still restores the original save, which is then recognized again.
    fs::path first;for(auto& folder:folders())if(fs::exists(folder/"README.txt")&&read(folder/"Slot0004.tfaf")==original)first=folder;
    check(!first.empty()&&read(first/"Slot0004.tfai")=="index"&&read(first/"Slot0004Start.gsi")=="meta"&&read(first/"test.world-3/runtime.rwp")=="fixture runtime"&&read(first/"test.world-3"/resource.path)=="fixture resource","backup is incomplete");
    fs::remove(slotFile("Later.gsi"));for(auto name:{"Slot0004.tfaf","Slot0004.tfai","Slot0004Start.gsi"})fs::copy_file(first/name,root/"Save"/name,fs::copy_options::overwrite_existing);
    check(load()&&backups("Slot0004")==4,"restored save not recognized");
    // A damaged or incomplete copy is no protection.
    write(first/"test.world-3"/resource.path,"damaged!resource");check(load()&&load()&&backups("Slot0004")==5,"damaged backup reused");
    // A new package revision needs its own backup, with both revisions.
    check(rw_state_save(),"revision fixture ledger failed");
    static RwPackage old=package;strcpy(old.directory,(root/"packages/3").string().c_str());strcpy(package.directory,(root/"packages/4").string().c_str());
    for(auto revision:{"3","4"}){write(root/"packages"/revision/"runtime.rwp",std::string("revision ")+revision);write(root/"packages"/revision/resource.path,"fixture resource");}
    package.revision=4;memset(package.digest,6,32);
    check(!load()&&backups("Slot0004")==5,"update allowed without the previous revision");
    earlier_package=&old;for(int i=0;i<10;i++)check(load(),"load with a new revision failed");
    check(backups("Slot0004")==6,"new revision not backed up once");
    bool both=false;for(auto& folder:folders())both|=read(folder/"test.world-3/runtime.rwp")=="revision 3"&&read(folder/"test.world-4/runtime.rwp")=="revision 4";
    check(both,"backup lacks a package revision");
    // A slot name that starts with this one is never mistaken for it.
    fs::create_directories(root/"Save/WorldUpdates/before-Slot0004-copy");check(load()&&backups("Slot0004")==6,"unknown folder changed the result");
    // A new backup keeps the first and the three most recent finished ones of its slot.
    auto updates=root/"Save/WorldUpdates";
    for(auto& folder:folders())fs::remove_all(folder);
    auto automatic=[&](const std::string& name,const std::string& slot="Slot0004"){auto folder=updates/name;write(folder/(slot+".tfaf"),"old "+name);write(folder/(slot+".tfai"),"index");write(folder/(slot+"Start.gsi"),"meta");
        write(folder/"test.world-3/runtime.rwp","revision 3");write(folder/"test.world-3"/resource.path,"fixture resource");
        write(folder/"README.txt","Renaissance pre-update backup\nModule directory: ./modules/Arcanum\nLoaded slot: "+slot+"\nCreated: 1\nRestore all slot files together.\n");return folder;};
    auto names=[&](const std::string& list){std::string wrong;for(int n=1;n<=9;n++){auto name="before-Slot0004-"+std::to_string(n==1?999:1000+n)+"-1";if(fs::exists(updates/name)!=(list.find(char('0'+n))!=std::string::npos))wrong+=char('0'+n);}return wrong;};
    for(int n=1;n<=9;n++)automatic("before-Slot0004-"+std::to_string(n==1?999:1000+n)+"-1");
    // Everything the engine did not write, or did not finish, is left alone.
    std::vector<fs::path> kept{automatic("before-Slot0004-900-1"),automatic("before-Slot0004-901-1"),automatic("before-Slot0004-902-1"),automatic("before-Slot0004-903-1"),automatic("before-Slot0004-904-1"),automatic("before-Slot0004-905-1"),automatic("before-Slot0004-my copy"),automatic("before-Slot0004-906-1-old"),automatic("my-backup"),automatic("before-Slot0001-907-1","Slot0001"),automatic("before-Slot0004-908-1","Slot0001"),automatic("before-Slot0004-909-1")};
    write(kept[0]/"note.txt","player note");write(kept[1]/"test.world-3/objects/mine.mob","player file");fs::create_directories(kept[2]/"folder");
    fs::remove(kept[3]/"README.txt");fs::rename(kept[11]/"test.world-3",kept[11]/"test.world-2");write(kept[4]/"test.world-3"/resource.path,"changed");fs::remove(kept[5]/"Slot0004.tfai");
    auto saveFiles=[&]{std::string all;for(auto& entry:fs::directory_iterator(root/"Save"))if(entry.is_regular_file())all+=entry.path().filename().string()+read(entry.path());return all;};
    write(slotFile(".tfaf"),"progress");auto saved=saveFiles();
    fail_copy=1;check(!load()&&names("123456789").empty(),"failed backup removed older ones");
    check(load()&&names("156789").empty(),"cleanup kept the wrong backups");
    check(load()&&names("156789").empty(),"reused backup changed older ones");
    for(auto& folder:kept)check(fs::exists(folder),"cleanup removed a folder it does not own");
    check(read(kept[0]/"note.txt")=="player note"&&read(kept[1]/"test.world-3/objects/mine.mob")=="player file"&&fs::exists(kept[1]/"README.txt")&&saveFiles()==saved,"cleanup changed player files");
    for(int i=0;i<20;i++){write(slotFile(".tfaf"),"progress "+std::to_string(i));check(load(),"load with new progress failed");}
    int finished=0;bool newest=false;for(auto& folder:folders())if(atoll(folder.filename().string().c_str()+16)>=999&&fs::exists(folder/"README.txt")){finished++;newest|=read(folder/"Slot0004.tfaf")=="progress 19";}
    check(finished==4&&newest&&names("1").empty(),"automatic backups are not limited");
    // A link is dropped without touching its target; a blocked removal never stops the update.
    auto linked=automatic("before-Slot0004-1001-1"),target=root/"elsewhere";fs::rename(linked/"test.world-3",target);fs::create_directory_symlink(target,linked/"test.world-3");
    write(slotFile(".tfaf"),"after link");check(load()&&!fs::exists(linked)&&read(target/"runtime.rwp")=="revision 3","cleanup followed a link");
    automatic("before-Slot0004-1002-1");fail_remove=1;write(slotFile(".tfaf"),"locked");check(load()&&!last_error[0]&&!fs::exists(updates/"before-Slot0004-1002-1/README.txt"),"blocked cleanup stopped the update");fail_remove=0;
    // Retried conflicts are logged once; the log keeps two bounded segments.
    auto log=root/"Save/WorldUpdates/updates.log",previousLog=root/"Save/WorldUpdates/updates.previous.log";
    check(rw_state_record(&package,&operations[1],RW_CONFLICT,"guard differs"),"conflict not recorded");auto logged=read(log);
    check(logged.find("guard differs")!=std::string::npos&&rw_state_record(&package,&operations[1],RW_CONFLICT,"guard differs")&&read(log)==logged,"retried conflict logged again");
    const size_t limit=1024*1024;write(log,std::string(limit-10,'x'));rw_log("p","o","applied","after rotation");
    check(fs::file_size(previousLog)==limit-10&&fs::file_size(log)<200&&read(log).find("after rotation")!=std::string::npos,"log not rotated");
    for(int i=0;i<3000;i++)rw_log("p","o","applied",std::string(1000,'y').c_str());
    check(fs::file_size(log)<=limit&&fs::file_size(previousLog)<=limit,"log exceeds its limit");
    rw_state_reset();check(fs::weakly_canonical(root).parent_path()==fs::canonical(fs::temp_directory_path()),"unsafe fixture cleanup path");fs::remove_all(root);puts("PASS: ledger persistence, immutability, skipped revisions, roof state, checksum, save publication and fault recovery, single backups, backup cleanup and bounded log");return 0;
}catch(const std::exception& e){fprintf(stderr,"%s\nFixture retained at %s\n",e.what(),root.string().c_str());return 1;}}
