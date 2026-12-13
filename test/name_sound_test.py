"""test/name_sound_test.py - pod/rt_lk.py NAME SAFETY phonetic match (Energy v6, 2026-12-12). python3 test/name_sound_test.py
Loads only the two pure functions (the brain module needs its pod env)."""
import ast, os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pod", "rt_lk.py"), encoding="utf-8").read()
mod = ast.parse(src); keep = [n for n in mod.body if (isinstance(n, ast.FunctionDef) and n.name in ("_edit1", "name_sound", "lead_name_match", "lead_name_agrees", "lead_e6_hold", "lead_e6_win"))
        or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "LEAD_GEN_E6_WIN_NONAME" for t in n.targets))]
ns = {}; exec(compile(ast.Module(body=keep, type_ignores=[]), "rt_lk_names", "exec"), ns)
ok_n = fail = 0
def check(c, m):
    global ok_n, fail
    print(("PASS " if c else "FAIL ") + m); ok_n += c; fail += (not c)
A = ns["lead_name_agrees"]; M = ns["lead_name_match"]
# the real pod case (zad7t43eybof6b / lh2k19moiliaom): realtime "Hi Nova, my name is Shuki." / whisper "Hi, Nova. My name is Shooky."
check(A("Shuki", ["Hi, Nova. My name is Shooky."]), "Shuki ~ Shooky (same sound) -> confirmed")
check(M("Shuki", ["Hi, Nova. My name is Shooky."]) == "Shooky", "the matching word of the other ear is returned (for the clearer spelling)")
for a, b in [("Mia", "Mea"), ("Leo", "Leo"), ("Katie", "Katy"), ("Zoey", "Zoe"), ("Philip", "Filip"), ("Jackie", "Jacky"), ("Lucas", "Lukas"), ("Noam", "Noam")]:
    check(A(a, [f"my name is {b}"]), f"{a} ~ {b} -> confirmed")
# really different names still block (2026-11-26 rig misreads). Note: one edit apart (e.g. Noa/Nora) was already accepted before v6 (_edit1)
for a, b in [("Shuki", "Shaky"), ("Shuki", "Shaquille"), ("Mia", "Max"), ("Leo", "Liam"), ("Noa", "Nina"), ("Ella", "Ellie Mae")]:
    check(not A(a, [f"my name is {b}"]), f"{a} vs {b} -> blocked")
check(not A("Shuki", ["Hi Nova"]), "no name in the other ear -> blocked")
# v6 name bug (pod wkol8wmn4z51ze): the brain never answers the name turn by itself; her cheer uses the CONFIRMED spelling or no name
H = ns["lead_e6_hold"]; W = ns["lead_e6_win"]
check(H("energy6", "NAME") and H("energy6", "GREET") and H("energy6", "LIGHT", ("NAME", None)), "energy6 GREET/NAME: her own answer is held for the page")
check(not H("energy6", "READY") and not H("energy4", "NAME") and not H("", "NAME"), "other steps / other games unchanged")
check("'Shuki'" in W("Shuki") and "Shooky" not in W("Shuki"), "cheer carries the confirmed spelling 'Shuki' only")
check("WITHOUT any name" in W(None), "unconfirmed name -> a cheer without a name")
print("\nALL PASS" if not fail else f"\n{fail} FAILED"); sys.exit(1 if fail else 0)
