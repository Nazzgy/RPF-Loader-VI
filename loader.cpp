// Read-only plugin-local archive registry. Does not change the game's device table.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <vector>
#include <mutex>
#include <stdexcept>
#include <string>

namespace fs = std::filesystem;
using Bytes = std::vector<unsigned char>;
using Index = std::map<uint64_t, Bytes>;
static Index registry;
using Names = std::map<uint32_t,uint64_t>;
static Names metadataNames;
static std::mutex guard;

static void require(bool ok) {
    if (!ok) throw std::runtime_error("unsupported or invalid plain archive");
}

template<class T> static T get(const Bytes& data, size_t at) {
    require(at <= data.size() && sizeof(T) <= data.size()-at);
    T v;
    memcpy(&v, data.data()+at, sizeof v);
    return v;
}

static Index typed(const Bytes& d, size_t count, Names& names) {
    size_t files=get<uint32_t>(d,96), resources=get<uint32_t>(d,120);
    require(files+resources==count);
    size_t columns=get<uint32_t>(d,32);
    size_t rows=64+columns*24;
    size_t base=(rows+columns*count+7)&~size_t(7);
    size_t rbase=count*8+files*24;
    size_t hashBase=rbase+resources*20;
    size_t end=(base+hashBase+(columns==4?count*4:0)+15)&~size_t(15);
    if(columns==4) require(get<uint64_t>(d,136)==0xB7076B6245D35FB5ULL &&
        get<uint32_t>(d,144)==count && get<uint32_t>(d,148)==hashBase && get<uint16_t>(d,152)==4);
    require(end<=d.size() && get<uint32_t>(d,4)==end && get<uint32_t>(d,8)==end);
    require(get<uint64_t>(d,64)==0x73BCB72DCE74F11FULL && get<uint32_t>(d,72)==count &&
            !get<uint32_t>(d,76) && get<uint16_t>(d,80)==8 &&
            get<uint64_t>(d,88)==0x33F70DFAF2C50989ULL && get<uint32_t>(d,100)==8*count &&
            get<uint16_t>(d,104)==24 && get<uint64_t>(d,112)==0xBA180AFB232D1B4BULL &&
            get<uint32_t>(d,124)==rbase && get<uint16_t>(d,128)==20);
    Index out;
    size_t fi=0,ri=0;
    for(size_t i=0;i<count;++i) {
        size_t row=rows+columns*i;
        require(d[row]==i);
        size_t length, prefix=0;
        if(d[row+1]==255) {
            require(ri<resources && d[row+2]==ri);
            size_t p=base+rbase+20*ri++;
            require(columns!=4 || d[p+16]==11);
            length=size_t(get<uint32_t>(d,p)&0x7ffffff0)+(get<uint32_t>(d,p+4)&0xfffffff0);
            require((get<uint32_t>(d,p)&0x7ffffff0) && (d[p+16]==3 || d[p+16]==11) &&
                    !d[p+17] && get<uint32_t>(d,p+8)==1+length/16 && get<uint32_t>(d,p+12)==end/16);
            prefix=16;
        } else {
            require(fi<files && d[row+1]==fi && d[row+2]==255);
            size_t p=base+count*8+24*fi++;
            length=get<uint64_t>(d,p+16);
            require(get<uint64_t>(d,p)==((11ULL<<40)|(end/16)) && length<=d.size() &&
                    get<uint64_t>(d,p+8)==(length+15)/16);
        }
        require(length && end+prefix+length<=d.size());
        auto first=d.begin()+end+prefix;
        auto key=get<uint64_t>(d,base+i*8);
        if(columns==4) require(d[row+3]==i && names.emplace(get<uint32_t>(d,base+hashBase+4*i),key).second);
        require(out.emplace(key,Bytes(first,first+length)).second);
        end=(end+prefix+length+15)&~size_t(15);
    }
    require(end==d.size());
    return out;
}

static Index parse(const Bytes& data, Names& names) {
    require(data.size() >= 112 && !memcmp(data.data(),"9FPR",4));
    size_t count = get<uint32_t>(data,36);
    require(count && count <= 255 && data[44]==1);
    require(!get<uint16_t>(data,26) && !get<uint32_t>(data,28) && !data[46]);
    auto columns=get<uint32_t>(data,32);
    if(columns==3 || columns==4) return typed(data,count,names);
    require(get<uint32_t>(data,32)==2);
    size_t start = (112+2*count+7)&~size_t(7);
    size_t end = (start+24*count+15)&~size_t(15);
    require(get<uint32_t>(data,8)==end && end<=data.size());
    require(!get<uint32_t>(data,4) || get<uint32_t>(data,4)==end);
    require(get<uint64_t>(data,64)==0x73BCB72DCE74F11FULL &&
            get<uint64_t>(data,88)==0x4EAA16DD829995BCULL);
    require(get<uint32_t>(data,72)==count && get<uint32_t>(data,96)==count &&
            !get<uint32_t>(data,76) && get<uint32_t>(data,100)==8*count &&
            get<uint16_t>(data,80)==8 && get<uint16_t>(data,104)==16);
    Index out;
    for(size_t i=0;i<count;i++) {
        require(data[112+2*i]==i && data[113+2*i]==i);
        auto key=get<uint64_t>(data,start+8*i);
        size_t pos=start+8*count+16*i;
        uint64_t stored=16ULL*get<uint32_t>(data,pos);
        uint64_t off=16ULL*get<uint32_t>(data,pos+4);
        auto raw=get<uint64_t>(data,pos+8);
        size_t length=raw&0xffffffffffffULL;
        require((raw>>48)==255 && length && stored==((length+15)&~size_t(15)));
        require(off==end && off+stored<=data.size());
        require(out.emplace(key,Bytes(data.begin()+off,data.begin()+off+length)).second);
        end+=stored;
    }
    require(end==data.size());
    return out;
}

static void load(const fs::path& dir, std::ostream& log) {
    size_t remaining=64*1024*1024;
    for(const auto& item:fs::directory_iterator(dir)) {
        auto path=item.path();
        if(path.extension()!=L".rpf" || !item.is_regular_file() || item.is_symlink()) continue;
        try {
            auto size=item.file_size();
            require(size<=remaining);
            Bytes data(size);
            std::ifstream input(path,std::ios::binary);
            require(bool(input.read(reinterpret_cast<char*>(data.data()),size)));
            Names names;
            auto entries=parse(data,names);
            std::lock_guard<std::mutex> lock(guard);
            for(auto& row:entries) require(!registry.count(row.first));
            for(auto& name:names) require(!metadataNames.count(name.first));
            log<<"loaded "<<path.filename()<<" entries="<<entries.size()<<"\n";
            registry.merge(entries);
            metadataNames.merge(names);
            remaining-=size;
        } catch(const std::exception& e) {
            log<<"rejected "<<path.filename()<<" "<<e.what()<<"\n";
        }
    }
}

// Copies the entry into caller memory. Returns required bytes, or zero when absent.
extern "C" __declspec(dllexport) size_t RpfVIRead(uint64_t key, void* dst, size_t capacity) {
    std::lock_guard<std::mutex> lock(guard);
    auto it=registry.find(key);
    if(it==registry.end()) return 0;
    auto& value=it->second;
    if(dst && capacity>=value.size()) memcpy(dst,value.data(),value.size());
    return value.size();
}

extern "C" __declspec(dllexport) size_t RpfVIReadMetadata(uint32_t hash,void* dst,size_t capacity) {
    uint64_t key;
    {
        std::lock_guard<std::mutex> lock(guard);
        auto it=metadataNames.find(hash);
        if(it==metadataNames.end()) return 0;
        key=it->second;
    }
    return RpfVIRead(key,dst,capacity);
}

static bool marker() {
    char buf[32]{};
    return RpfVIRead(0x94AB24C8A76D7E6EULL,buf,sizeof buf)==14 &&
           !memcmp(buf,"RPF Loader VI\n",14);
}

static bool pickupReady() {
    const uint32_t names[]={0x0b767c99,0xec523180,0x484d7133,0xd4a24177,0x86623016,0x7fedcfd2,
                            0xb66b35e7,0x4aa733eb};
    for(auto hash:names) if(!RpfVIReadMetadata(hash,nullptr,0)) return false;
    return RpfVIRead(0xb79f402a7e76753cULL,nullptr,0)==22*8 &&
           RpfVIRead(0x38a3a8205118ee9eULL,nullptr,0)==52*8 &&
           RpfVIRead(0xfc3fb8358d79fb32ULL,nullptr,0)==52*8;
}

#ifdef SELFTEST
#include <iostream>
int wmain(int argc, wchar_t** argv) {
    if(argc!=2 && argc!=3) return 2;
    load(argv[1],std::cout);
    if(argc==3) {
        if(std::wstring(argv[2])==L"pickup") return pickupReady()?0:1;
        char buf[32]{};
        return RpfVIReadMetadata(std::stoul(argv[2],nullptr,16),buf,sizeof buf)==14 &&
               !memcmp(buf,"RPF Loader VI\n",14) ? 0 : 1;
    }
    return marker()?0:1;
}
#else
static HMODULE module;
static void (*waitFrame)(DWORD);
// Explicit load-only trial on a valid model. Never asks the game to create an entity.
static void streamCheck(std::ostream& log) {
    auto api=GetModuleHandleW(L"ViceHook.dll");
    auto exists=reinterpret_cast<BOOL (*)(uint64_t)>(GetProcAddress(api,"nativeExists"));
    auto init=reinterpret_cast<void (*)(uint64_t)>(GetProcAddress(api,"nativeInit"));
    auto push=reinterpret_cast<void (*)(uint64_t)>(GetProcAddress(api,"nativePush64"));
    auto call=reinterpret_cast<uint64_t* (*)()>(GetProcAddress(api,"nativeCall"));
    constexpr uint64_t valid=0xF848F103C6D37271ULL, vehicle=0xD21824F5CAB09D98ULL,
        request=0x9DB903CF05D701C5ULL, loaded=0x622A2E49ED7C4747ULL, release=0xD742B065B5269106ULL;
    if(!exists || !init || !push || !call) return;
    for(auto id:{valid,vehicle,request,loaded,release}) if(!exists(id)) return;
    for(auto key:{0x0BF60E4074345147ULL,0x057143E075F87F7AULL,0xED31631EC36ADEA3ULL}) {
        auto test=[&](uint64_t id){
            init(id); push(key);
            auto result=call();
            return result && uint32_t(*result);
        };
        if(!test(valid) || !test(vehicle)) continue;
        log<<"stream key="<<std::hex<<key<<std::dec<<" before="<<test(loaded)<<std::endl;
        init(request); push(key); push(0); call();
        unsigned i=0;
        while(!test(loaded) && i++<120) waitFrame(50);
        const bool ok=test(loaded);
        log<<"stream key="<<std::hex<<key<<std::dec<<" loaded="<<ok<<std::endl;
        init(release); push(key); call();
    }
}
// Query on the ViceHook script fiber. The menu's vehicle list is independent.
static void checkEngine(std::ostream& log) {
    auto api=GetModuleHandleW(L"ViceHook.dll");
    auto exists=reinterpret_cast<BOOL (*)(uint64_t)>(GetProcAddress(api,"nativeExists"));
    auto init=reinterpret_cast<void (*)(uint64_t)>(GetProcAddress(api,"nativeInit"));
    auto push=reinterpret_cast<void (*)(uint64_t)>(GetProcAddress(api,"nativePush64"));
    auto call=reinterpret_cast<uint64_t* (*)()>(GetProcAddress(api,"nativeCall"));
    if(!exists || !init || !push || !call) { log<<"model query unavailable\n"; return; }
    auto query=[&](uint64_t native,uint64_t key) {
        if(!exists(native)) return -1;
        init(native);
        push(key);
        auto value=call();
        return value ? int(uint32_t(*value)!=0) : -1;
    };
    for(auto key:{0x0BF60E4074345147ULL,0x057143E075F87F7AULL,
                  0xED31631EC36ADEA3ULL,0x699892DC9A368617ULL,
                  0x25B3E133999DA35EULL,0xFBDBCF412C1E487FULL,0x61BF07BCBF7EB65FULL}) {
        log<<"engine key="<<std::hex<<key<<std::dec
           <<" catalog="<<query(0x8E930071290C4928ULL,key)
           <<" valid="<<query(0xF848F103C6D37271ULL,key)
           <<" vehicle="<<query(0xD21824F5CAB09D98ULL,key)
           <<" plugin_bytes="<<RpfVIRead(key,nullptr,0)<<"\n";
    }
    log.flush();
}
static void run() {
    try {
        wchar_t path[32768];
        DWORD n=GetModuleFileNameW(module,path,32768);
        require(n && n<32768);
        auto dir=fs::path(path).parent_path()/L"RpfLoaderVI";
        std::ofstream log(dir/L"loader.log",std::ios::app);
        log<<"plugin start pid="<<GetCurrentProcessId()<<"\n";
        load(dir,log);
        log<<"sample_read="<<marker()<<" scope=plugin\n";
        if(GetEnvironmentVariableW(L"BTVI_TRIAL",nullptr,0)) {
            log<<"pickup_metadata_and_links="<<pickupReady()<<" scope=plugin\n";
            checkEngine(log);
            wchar_t stream[2]{};
            if(GetEnvironmentVariableW(L"BTVI_STREAM_TEST",stream,2)==1 && stream[0]==L'1')
                streamCheck(log);
            waitFrame(15000);
            checkEngine(log);
        }
    } catch(...) { OutputDebugStringW(L"RpfLoaderVI: package scan failed"); }
    for(;;) waitFrame(1000);
}
BOOL WINAPI DllMain(HINSTANCE self,DWORD reason,LPVOID reserved) {
    if(reason!=DLL_PROCESS_ATTACH && reason!=DLL_PROCESS_DETACH) return TRUE;
    auto api=GetModuleHandleW(L"ViceHook.dll");
    if(!api) return reason!=DLL_PROCESS_ATTACH;
    if(reason==DLL_PROCESS_ATTACH) {
        module=self;
        auto reg=reinterpret_cast<void (*)(HMODULE,void (*)())>(GetProcAddress(api,"scriptRegister"));
        waitFrame=reinterpret_cast<void (*)(DWORD)>(GetProcAddress(api,"scriptWait"));
        if(!reg || !waitFrame) return FALSE;
        reg(self,run);
    } else if(!reserved) {
        auto unreg=reinterpret_cast<void (*)(HMODULE)>(GetProcAddress(api,"scriptUnregister"));
        if(unreg) unreg(self);
    }
    return TRUE;
}
#endif
