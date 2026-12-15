"""Temporary stock path controls for checking which story groups run."""
from copy import deepcopy
from collections import Counter
import re
import xml.etree.ElementTree as ET

PHASES = {
    "default": "GROUP_DEFAULT",
    "early": "INIT_LEVEL_WITH_MAP_UNLOADED_PRE",
    "level": "INIT_LEVEL_WITH_MAP_UNLOADED",
}


def observations(lines):
    """Count requests, not successful opens. Ignore launcher and plugin messages."""
    seen = Counter()
    pattern = re.compile(r"title path: passed to the host path=g:/pack/story000/data/([^ ]+) host=")
    for line in lines:
        match = pattern.search(line.lower().replace(chr(92), "/"))
        if match:
            seen[match[1]] += 1
    if not seen["setup2.xml"] or not seen["content.xml"]:
        raise ValueError("Incomplete story trace")
    return {key:dict(include=seen["btvi_"+key+".meta"],stock=seen["btvi_"+key+".rpf"],
                     catalog=sum(n for path,n in seen.items() if path.startswith("btvi_"+key+"_catalog")))
            for key in PHASES}


def document(tree):
    return ET.tostring(tree, encoding="utf-8", xml_declaration=True)


def lookup_change(change):
    """Observe optional lookup paths. No synthetic resource is mounted."""
    root = ET.fromstring(change)
    entries = root.find("fileList")
    if entries.find("Item[last()]/fileType").text != "PTFXASSETINFO_FILE":
        raise ValueError("Missing stock lookup control")
    for kind,leaf in (
        ("VEHICLE_METADATA_FILE","btvi_info.meta"),
        ("VEHICLE_METADATA_FILE","btvi_info.zmt"),
        ("VEHICLE_VARIATION_FILE","btvi_variation"),
        ("STREAMING_FILE","btvi_stream.zmt"),
        ("STREAMING_FILE","btvi_stream.zft"),
        ("MODEL_INDICES_FILE","btvi_indices"),
    ):
        item = ET.SubElement(entries,"Item")
        ET.SubElement(item,"filename").text = "$(target)/data/vehicles/"+leaf
        ET.SubElement(item,"fileType").text = kind
        ET.SubElement(item,"flags").text = "Persistent"
        ET.SubElement(item,"contents").text = "CONTENTS_DEFAULT"
    return document(root)


def phase_files(lib, loc, base, content, change, catalog):
    setup = ET.fromstring(lib.read(loc,"setup2.xml","")[0])
    groups = setup.find("contentChangeSetGroups")
    original = ET.fromstring(change)
    parts = original.find("fileList")
    controls = parts.findall("Item")
    if len(controls)!=4 or any(i.findtext("fileType") != "RPF_FILE" for i in controls[:3]):
        raise ValueError("Unexpected VFX group")
    included = content.find("includedChangesets")
    files = []
    for (label, phase), item in zip(PHASES.items(), controls):
        name = "btvi_"+label
        group = next((g for g in groups if g.findtext("NameHash")==phase),None)
        if group is None:
            group = ET.SubElement(groups,"Item")
            ET.SubElement(group,"NameHash").text = phase
            ET.SubElement(group,"ContentChangeSets")
        ET.SubElement(group.find("ContentChangeSets"),"Item").text = name
        include = ET.SubElement(included,"Item")
        ET.SubElement(include,"loadPath").text = "$(root)/"+name+".meta"
        ET.SubElement(include,"changesetIncludeFlags").text = "kDefault"
        current = deepcopy(original)
        current.find("id").text = name
        target = current.find("fileList")
        target.clear()
        source = item.findtext("filename").removeprefix("$(target)/").removesuffix(".rpf")
        entry = lib.match(lib.entries(loc),source,"rpf")
        if entry.size > 4<<20 or entry.chunks or entry.cipher:
            raise ValueError("Incompatible stock control")
        with (lib.root/loc).open("rb") as stream:
            stream.seek(entry.offset)
            data = stream.read(entry.size)
        if data[:4]!=b"9FPR" or len(data)!=entry.size:
            raise ValueError("Stock control unavailable")
        files.append((base/(name+".rpf"),data))
        parts.remove(item)
        item.find("filename").text = "$(target)/"+name+".rpf"
        target.append(item)
        metadata = deepcopy(item)
        metadata.find("filename").text = "$(target)/"+name+"_catalog"
        metadata.find("fileType").text = "VEHICLE_METADATA_FILE"
        target.append(metadata)
        files.append((base/(name+"_catalog.zmt"),catalog))
        files.append((base/(name+".meta"),document(current)))
    files.extend([(base/"btvi_probe.meta",document(original)),
                  (base/"content.xml",document(content)),(base/"setup2.xml",document(setup))])
    return files
