"""Cross-check one VISE session, the current ASI log and launcher output."""
import argparse
from pathlib import Path
import re


def verify(pid, vise, loader, runner):
    def require(condition, reason):
        if not condition:
            raise ValueError(reason)
    require(pid.isdecimal(), "Missing process ID")
    session=loader.split("plugin start pid=")[-1].splitlines()
    require(session and session[0].strip()==pid,"Loader PID mismatch")
    text="\n".join(session)
    event=vise.lower().replace(chr(92),"/")
    for stem in ("btvipic","btvipic_mid","btvipic_hi"):
        match=re.search(r"\[stream:registered_addon\][^\n]*/addon/"+stem+r"\.zft .*?typeid=3\b",event)
        require(match,"Missing streaming registration: "+stem)
    require("pickup_metadata_and_links=1" in text,"Missing private metadata")
    for key in ("bf60e4074345147","57143e075f87f7a"):
        require("engine key="+key+" catalog=1 valid=1 vehicle=1" in text,"Model absent: "+key)
    require("stream key=57143e075f87f7a loaded=1" in text,"Candidate did not load")
    require("file patches: a piece served modded" in runner,"No metadata overlay evidence")
    require("unhandled exception" not in runner,"Launcher exception")
    trial=event.split("btvi donor=")[-1]
    require(trial.startswith("0bf60e4074345147 kind=1 copy=057143e075f87f7a kind=1 ") and
            "mode=btvipic" in trial.splitlines()[0],"Candidate was not requested independently")
    result="btvi spawn result=0 created=1"
    identity="btvi get_entity_model=057143e075f87f7a matches_request=1 is_btvipic=1"
    require(result in trial and identity in trial and trial.index(result)<trial.index(identity),
            "No verified candidate entity")
    return "Verified btvipic 057143E075F87F7A via Kerosene"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pid")
    for k in ("vise","loader","runner"):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    print(verify(args.pid,*(path.read_text(encoding="utf-8",errors="replace")
                            for path in (args.vise,args.loader,args.runner))))
