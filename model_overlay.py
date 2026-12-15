"""Build a same-size vehicle metadata resource for the launcher's optional file overlay."""
import argparse
from pathlib import Path
import struct
import sys

MODEL = 0xe59aa857
ROOT = 0xd25ffb01
HANDLING_ID = 0xec41bd9c


def check(ok, message):
    if not ok:
        raise ValueError(message)


def resolve(db, ref, size):
    block = (ref & 0xfffff)-1
    offset = (ref >> 20) & ((1<<36)-1)
    check(0<=block<len(db.regions),"Missing region")
    kind,length,base = db.regions[block]
    check(offset+size<=length,"Out of bounds reference")
    return kind,base+offset


def models(db):
    result = {}
    (root,fields), = db.rows(ROOT)
    for slot in db.array(root+fields[0xb411fa7e],8):
        kind,pos = resolve(db,db.val(slot,"Q"),8)
        if kind != MODEL:
            continue
        _,fields = db.types[kind]
        tag,start = resolve(db,db.val(pos+fields[0xb939623],"Q"),1)
        check(tag==16,"Unexpected model name")
        name = db.data[start:db.data.index(b"\0",start)].decode("ascii").lower()
        check(name not in result,"Duplicate model name")
        result[name] = db.val(pos+fields[HANDLING_ID])
    return result


def handling_names(lib):
    from blender_tools_vi import stock_clone
    data=stock_clone.Registry(lib.read("data.rpf","data/vehiclehandling","zmt")[0])
    kind=0x90779a14
    stride=data.strides[kind]
    check(stride==72,"Unexpected handling layout")
    return {data.u(pos+8) for t,start,length in data.blocks.values() if t==kind
            for pos in range(start,start+length,stride)}


def validate_handling(db,known):
    for kind,field in ((MODEL,HANDLING_ID),(0x51019114,0xfb1f80ff),(0xfc1c7000,0xfb1f80ff)):
        for pos,cols in db.rows(kind):
            value=db.val(pos+cols[field])
            if not value and kind==0xfc1c7000:
                continue
            check(value in known,f"Unresolved handling reference {value:08x}")


def assembly_links(db, name):
    """Compare the recipe graph, including references to the shared stock chassis."""
    from blender_tools_vi import archive,profiles
    donor=archive.name64("picador")
    key=archive.name64(name)
    chassis,=[db.val(p+8) for p,_ in db.rows(0x77f2b89e) if db.val(p+32,"Q")==donor]
    mods={db.val(p+8) for p,_ in db.rows(0x0caef606) if chassis in db.values(p+32)}
    presets={db.val(p+8) for p,_ in db.rows(0x78814510) if db.val(p+24,"Q")==key}
    configs=[p for p,_ in db.rows(0x51019114) if db.val(p+16) in presets]
    variations=[p for p,_ in db.rows(0xfc1c7000) if db.val(p+24,"Q")==key]
    check(all(db.val(p+20)==profiles.joaat("picador") for p in configs),"Incorrect handling")
    check(all(db.val(p+12) in presets for p in variations),"Missing variation preset")
    return dict(presets=len(presets),configs=len(configs),variations=len(variations),
                chassis_links=sum(not mods.isdisjoint(db.values(p+32)) for p in configs),
                parts=[tuple(db.values(p+32)) for p in configs])


def add_recipes(db, regions, name="btvipic", keep_label=False):
    from blender_tools_vi import archive, profiles
    source,target = map(profiles.joaat,("picador",name))
    linked=[]
    for kind,block,field in ((0x51019114,41,20),(0xfc1c7000,57,16),(0x78814510,75,12)):
        check(db.regions[block-1][0]==kind,"Unexpected recipe layout")
        for p,_ in db.rows(kind):
            if db.val(p+field)==source:
                linked.append((kind,block,field,p))
    check(len(linked)==37 and linked[-1][1]==75,"Unexpected recipe count")
    preset=db.val(linked[-1][3]+8)
    def rename(key):
        return profiles.joaat(f"{name}/{key:08x}")
    for kind,block,field,p in linked:
        row=bytearray(db.data[p:p+db.types[kind][0]])
        struct.pack_into("<I",row,8,rename(db.val(p+8)))
        # Configurations and variations reference the original handling table.
        if block==75 and not keep_label:
            struct.pack_into("<I",row,field,target)
        if block!=75:
            check(db.val(p+field-4)==preset,"Unknown preset reference")
            struct.pack_into("<I",row,field-4,rename(preset))
        if block!=41:
            check(db.val(p+24,"Q")==archive.name64("picador"),"Unexpected model key")
            struct.pack_into("<Q",row,24,archive.name64(name))
        regions[6].extend(struct.pack("<Q",block | len(regions[block])<<20))
        regions[block].extend(row)
    return len(linked)


def expand(db, recipes=False, adjacent=False, name_only=False, swap_slots=False, control=False,
           control_first=False):
    from blender_tools_vi import profiles,metadata
    old = models(db)
    check(len(old)==327 and "btvipic" not in old,"Unexpected source model list")
    check(profiles.joaat("btvipic") not in old.values(),"Model key collision")
    (model,fields), = [(p,f) for p,f in db.rows(MODEL)
                       if db.val(p+f[HANDLING_ID])==profiles.joaat("picador")]
    (root,root_fields), = db.rows(ROOT)
    array = root+root_fields[0xb411fa7e]
    count,capacity,ref = struct.unpack_from("<IIQ",db.data,array)
    check(count==capacity and ref==6 and db.regions[5][:2]==(7,8*count),"Unknown root array")
    stride = db.types[MODEL][0]
    table = db.val(56,"Q")-0x50000000
    check(db.regions[9][0]==16 and db.regions[120][0]==MODEL and stride==1152,"Unknown model region")
    original = db.data
    image = bytearray(original)
    regions = {i:bytearray(original[p:p+n]) for i,(k,n,p) in enumerate(db.regions,1)}
    record = bytearray(original[model:model+stride])
    for offset in ((8,) if name_only else (8,40)):
        _,p = resolve(db,db.val(model+offset,"Q"),8)
        check(original[p:p+8]==b"picador\0","Wrong donor string")
        struct.pack_into("<Q",record,offset,10 | len(regions[10])<<20)
        regions[10].extend(b"btvipic\0")
    for offset in (fields[0x120e5836],):
        check(db.val(model+offset)==old["picador"],"Unexpected secondary identity")
        if not name_only:
            struct.pack_into("<I",record,offset,profiles.joaat("btvipic"))
    added=1+add_recipes(db,regions,keep_label=name_only) if recipes and not control else 1
    regions[6].extend(struct.pack("<Q",121 | len(regions[121])<<20))
    regions[121].extend(record)
    check(not control_first or control,"Missing fragment control")
    if control:
        check(not (name_only or swap_slots or (recipes and control_first)),"Unsupported control combination")
        extra=bytearray(record)
        for offset in (8,40):
            struct.pack_into("<Q",extra,offset,10 | len(regions[10])<<20)
            regions[10].extend(b"picador_hi\0")
        for offset in (fields[0x120e5836],):
            struct.pack_into("<I",extra,offset,profiles.joaat("picador_hi"))
        if recipes:
            added+=add_recipes(db,regions,"picador_hi")
        regions[6].extend(struct.pack("<Q",121 | len(regions[121])<<20))
        regions[121].extend(extra)
        if control_first:
            regions[121][-2*stride:]=extra+record
        added+=1
    if adjacent:
        pointer=121 | (model-db.regions[120][2])<<20
        indices = [i for i in range(count) if struct.unpack_from("<Q",regions[6],8*i)[0]==pointer]
        check(len(indices)==1,"Expected one donor root")
        at=(indices[0]+1)*8
        listing=regions[6]
        regions[6]=listing[:at]+listing[count*8:]+listing[at:count*8]
    if swap_slots:
        # Put the candidate in the donor's original physical slot, preserving
        # the logical order of the two records and the donor's original fields.
        original_offset=model-db.regions[120][2]
        extra_offset=len(regions[121])-stride
        regions[121][extra_offset:]=original[model:model+stride]
        regions[121][original_offset:original_offset+stride]=record
        refs={121 | original_offset<<20:121 | extra_offset<<20,
              121 | extra_offset<<20:121 | original_offset<<20}
        hits=0
        for at in range(0,len(regions[6]),8):
            current=struct.unpack_from("<Q",regions[6],at)[0]
            if current in refs:
                struct.pack_into("<Q",regions[6],at,refs[current])
                hits+=1
        check(hits==2,"Unexpected model slot references")
    # Keep logical block IDs stable. Move small regions into verified zero padding.
    moved = (94,95,85) if recipes else (10,)
    start,end = db.regions[5][2],table if recipes else db.regions[9][2]+db.regions[9][1]
    check(0<start<end<=table and root>table,"Unsupported region order")
    tail = len(original)-sum((len(regions[i])+15)&~15 for i in moved)
    check(not any(original[tail:]),"No free resource padding")
    cursor = start
    for p,i,n in sorted((p,i,n) for i,(_,n,p) in enumerate(db.regions,1) if start<=p<end):
        desc = table+16*(i-1)
        check(db.val(desc+8,"Q")==0x50000000+p,"Unsupported resource pointer")
        target = tail if i in moved else cursor
        data = regions[i]
        check(target+len(data)<=(len(image) if i in moved else end),"Region capacity exceeded")
        if i in moved:
            tail=(target+len(data)+15)&~15
        else:
            cursor = (target+len(data)+15)&~15
        struct.pack_into("<IQ",image,desc+4,len(data),0x50000000+target)
        image[target:target+len(data)] = data
    image[cursor:end] = bytes(end-cursor)
    struct.pack_into("<II",image,array,count+added,count+added)
    clone = metadata.PSO(bytes(image),len(image))
    for i,(kind,n,p) in enumerate(clone.regions,1):
        if kind==ROOT:
            regions[i][array-root:array-root+8] = struct.pack("<II",count+added,count+added)
        check(image[p:p+n]==regions[i],"Region changed unexpectedly")
    wanted=dict(old,btvipic=old["picador"])
    if control:
        wanted["picador_hi"]=old["picador"]
    check(models(clone)==wanted,"Model readback failed")
    if recipes:
        target_name="picador_hi" if control else "btvipic"
        check(assembly_links(clone,target_name)==assembly_links(db,"picador"),"Recipe graph mismatch")
    return bytes(image)


def parts(db):
    return {i:bytearray(db.data[p:p+n]) for i,(_,p,n) in db.blocks.items()}


def catalog_image(db,control=False):
    from blender_tools_vi import profiles
    from tools.mount_trial import rebuild
    from tools.vehicle_reference import priority_list
    from vehicle_catalog import catalog_names
    from bisect import bisect_left
    before = catalog_names(db)
    check(len(before[0])==327 and "btvipic" not in before[0],"Unexpected catalog")
    blocks = parts(db)
    check(db.root==5 and db.blocks[3][0]==68 and db.blocks[4][0]==16,"Unexpected catalog regions")
    # Reuse identical external names in the string pool, preserving all logical rows.
    pool, offsets = bytearray(), {}
    for owner in (5,3):
        data=blocks[owner]
        for at in (range(0,len(data),16) if owner==3 else [0]):
            if data[at+15]&128:
                continue
            ref,n=struct.unpack_from("<QH",data,at)
            check(ref&0xfffff==4,"Unexpected name reference")
            value=blocks[4][ref>>20:(ref>>20)+n+1]
            check(len(value)==n+1 and value[-1]==0,"Bad external name")
            key=bytes(value)
            if key not in offsets:
                offsets[key]=len(pool)
                pool.extend(value)
            struct.pack_into("<Q",data,at,4 | offsets[key]<<20)
    additions=["btvipic","picador_hi"] if control else ["btvipic"]
    target=len(blocks[4])-32*len(additions)
    check(len(pool)<=target,"Insufficient repeated names")
    blocks[4]=pool.ljust(target,b"\0")
    strings=bytearray()
    cursor=0
    for owner,field in ((5,48),(5,64),(2,32),(5,112),(5,128)):
        n,cap,ptr=struct.unpack_from("<IIQ",blocks[owner],field)
        check(n==cap and ptr==(3 | cursor<<20),"Unknown string slice")
        rows=blocks[3][cursor:cursor+16*n]
        cursor+=16*n
        if field in (64,32):
            for name in reversed(additions):
                at=16*bisect_left(before[0],name)
                rows[at:at]=name.encode().ljust(15,b"\0")+bytes([128+len(name)])
                n+=1
        struct.pack_into("<IIQ",blocks[owner],field,n,n,3 | len(strings)<<20)
        strings.extend(rows)
    check(cursor==len(blocks[3]),"Incomplete name pool")
    blocks[3]=strings
    priority=list(priority_list(db.data))
    check(len(priority)==329 and len(blocks[6])==4*len(priority),"Unknown priority list")
    for name in reversed(additions):
        priority.insert(priority.index(profiles.joaat("picador"))+1,profiles.joaat(name))
    blocks[6]=bytearray(struct.pack(f"<{len(priority)}I",*priority))
    struct.pack_into("<II",blocks[1],8,len(priority),len(priority))
    new=rebuild(db,blocks)
    check(len(new.data)==len(db.data) and new.merged_files()==db.merged_files(),"Catalog size or merge changed")
    check(catalog_names(new)==[sorted(a+additions,key=str.lower) for a in before],"Name mismatch")
    check(list(priority_list(new.data))==priority,"Priority mismatch")
    return new.data


def class_image(db,control=False,independent=False):
    from blender_tools_vi import archive,stock_clone
    from tools.mount_trial import rebuild
    blocks=parts(db)
    _,count=db.body("picador")
    check(db.root==7 and len(blocks[8])==8*count and db.u(db.blocks[7][1]+48,"Q")==8,"Class root mismatch")
    check(len(blocks[9])==7449 and blocks[9]==b"\1\2\1"*2483,"Unexpected LOD flags")
    if independent:
        check(not control,"Independent LODs cannot be combined with the fragment control")
        image,_=db.with_vehicle("picador","btvipic")
        result=fit_registry(db,parts(stock_clone.Registry(image)),count+2)
        check(result.body("picador")==result.body("btvipic"),"LOD order mismatch")
        return result.data
    for i,kind in ((1,stock_clone.VEHICLE),(4,stock_clone.ARCHETYPE)):
        check(db.blocks[i][0]==kind,"Unexpected class block")
        p=db.find(kind,archive.name64("picador"))
        row=bytearray(db.data[p:p+db.strides[kind]])
        struct.pack_into("<Q",row,8,archive.name64("btvipic"))
        blocks[8].extend(struct.pack("<Q",i | len(blocks[i])<<20))
        blocks[i].extend(row)
    added=2
    if control:
        for i,kind in ((1,stock_clone.VEHICLE),(4,stock_clone.ARCHETYPE)):
            row=blocks[i][-db.strides[kind]:]
            struct.pack_into("<Q",row,8,archive.name64("picador_hi"))
            blocks[8].extend(struct.pack("<Q",i | len(blocks[i])<<20))
            blocks[i].extend(row)
        added+=2
    struct.pack_into("<II",blocks[7],40,count+added,count+added)
    new=fit_registry(db,blocks,count+added)
    for kind in (stock_clone.VEHICLE,stock_clone.ARCHETYPE):
        new.find(kind,archive.name64("btvipic"))
    return new.data


def fit_registry(db,blocks,expected_count):
    from tools.mount_trial import rebuild
    # Share equal three-byte LOD flags without changing body keys.
    growth=sum(((len(blocks[i])+15)&~15)-((n+15)&~15) for i,(_,_,n) in db.blocks.items())
    keep=((len(blocks[9])+15)&~15)-growth
    keep-=keep%3
    check(keep>0,"No room for class records")
    for at in range(0,len(blocks[4]),176):
        n,cap,ptr=struct.unpack_from("<IIQ",blocks[4],at+32)
        check((n,cap,ptr&0xfffff)==(3,3,9) and (ptr>>20)%3==0,"Invalid LOD flags")
        if (ptr>>20)+3>keep:
            struct.pack_into("<Q",blocks[4],at+40,9)
    del blocks[9][keep:]
    new=rebuild(db,blocks)
    check(len(new.data)==len(db.data) and new.body("picador")[1]==expected_count,"Class size mismatch")
    return new


def write_parts(lib,out,loc,stem,image):
    path,base,_=lib.locate(loc)
    row=lib.match(lib.entries(loc),stem,"zmt")
    check(not row.cipher and len(image)==row.size,"Unexpected entry layout")
    offset=base+row.offset+(16 if row.virtual else 0)
    pos=0
    for stored,size,_ in row.chunks:
        with (out/f"{path.name}@{offset:x}.bin").open("xb") as stream:
            stream.write(image[pos:pos+size])
        pos+=size
        offset+=(stored+15)&~15
    check(pos==len(image),"Incomplete chunk coverage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools",type=Path)
    parser.add_argument("game",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--independent-lods",action="store_true")
    parser.add_argument("--control",action="store_true",help="Include picador_hi as an existing-fragment control")
    parser.add_argument("--control-first",action="store_true",help="Put the fragment control before the candidate")
    parser.add_argument("--recipes",action="store_true")
    parser.add_argument("--adjacent",action="store_true")
    parser.add_argument("--swap-slots",action="store_true")
    parser.add_argument("--name-only",action="store_true",help="Keep donor auxiliary keys for a diagnostic run")
    args = parser.parse_args()
    if args.independent_lods and (not args.full or args.control):
        parser.error("--independent-lods requires --full without --control")
    root = args.game.resolve()
    out = args.output.resolve()
    check(not out.is_relative_to(root) and not out.exists(),"Choose a new private directory outside the game")
    sys.path.insert(0,str(args.tools.resolve(strict=True)))
    from blender_tools_vi import archive,profiles,vehicle,stock_clone,metadata
    lib = archive.library(root)
    loc = profiles.ARCHIVE
    path,base,_ = lib.locate(loc)
    row = lib.match(lib.entries(loc),"lights_and_vehicleinfo","zmt")
    check(row.virtual==row.size and len(row.chunks)==1 and not row.cipher,"Unexpected resource layout")
    image = expand(vehicle.load(lib,"lights_and_vehicleinfo"),args.recipes,args.adjacent,args.name_only,
                   args.swap_slots,args.control,args.control_first)
    check(len(image)==row.size,"Resource length changed")
    validate_handling(metadata.PSO(image,len(image)),handling_names(lib))
    out.mkdir(parents=True)
    write_parts(lib,out,loc,"lights_and_vehicleinfo",image)
    if args.full:
        pickup="levels.rpf/"+archive.CARS+"pickup.rpf"
        for location,stem,make in ((loc,"vehiclecontent",catalog_image),
                                     (pickup,"vehicles_cars_pickup",class_image)):
            original=stock_clone.Registry(lib.read(location,stem,"zmt")[0])
            kwargs={"independent":args.independent_lods} if make is class_image else {}
            write_parts(lib,out,location,stem,make(original,control=args.control,**kwargs))
    print("Prepared",328+int(args.control),"model definitions in",len(image),"bytes")


if __name__=="__main__":
    main()
