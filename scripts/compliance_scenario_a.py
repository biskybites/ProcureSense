"""ONE definition -> spec, submittal and ground truth (guide 8.1 rule 3). All content is SYNTHETIC."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "scenario_a_switchgear"
FOOT = "SYNTHETIC SAMPLE for hackathon demonstration. Not a real offer or specification."

# type, op/val/stds for expected; sub = (name, value) row in submittal or None; truth = planted correct status
DEFS = [
 dict(c="2.1.A", spec="System voltage shall be 480 V, three-phase, four-wire, 60 Hz.", m=True, t="numeric", op="==", val="480 V", sub=("System voltage", "480 V, three-phase, four-wire, 60 Hz"), sv="480 V", truth="complies"),
 dict(c="2.1.B", spec="Main bus shall be rated not less than 4000 A.", m=True, t="numeric", op=">=", val="4000 A", sub=("Main bus rating", "4000 A"), sv="4000 A", truth="complies"),
 dict(c="2.1.C", spec="Short-circuit current rating shall be not less than 65 kA.", m=True, t="numeric", op=">=", val="65 kA", sub=("Short-circuit current rating", "50 kA"), sv="50 kA", truth="deviates"),
 dict(c="2.1.D", spec="Short-time withstand rating shall be not less than 65 kA.", m=True, t="numeric", op=">=", val="65 kA", sub=("Short-time withstand rating", "65,000 A"), sv="65,000 A", truth="complies"),  # unit trap
 dict(c="2.1.E", spec="Main bus shall be copper.", m=True, t="feature", sub=("Bus material", "Copper, tin-plated"), verdict="complies", truth="complies"),
 dict(c="2.1.F", spec="Overall lineup depth shall not exceed 48 in.", m=True, t="numeric", op="<=", val="48 in", sub=("Lineup depth", "54 in"), sv="54 in", truth="deviates"),
 dict(c="2.1.G", spec="Overall lineup height shall not exceed 90 in.", m=True, t="numeric", op="<=", val="90 in", sub=("Lineup height", "86 in"), sv="86 in", truth="complies"),
 dict(c="2.2.A", spec="Switchgear shall be listed to UL 1558.", m=True, t="standard", stds=["UL 1558"], sub=("Listing", "UL 1558"), truth="complies"),
 dict(c="2.2.B", spec="Switchgear shall be constructed to ANSI/IEEE C37.20.1-2015.", m=True, t="standard", stds=["ANSI/IEEE C37.20.1-2015"], sub=("Construction standard", "IEEE C37.20.1-2002"), truth="deviates"),  # edition mismatch
 dict(c="2.2.C", spec="Enclosures shall be NEMA 1.", m=True, t="standard", stds=["NEMA 1"], sub=("Enclosure", "NEMA 1"), truth="complies"),
 dict(c="2.3.A", spec="Main breaker shall be a draw-out, electrically operated power circuit breaker.", m=True, t="feature", sub=("Main breaker", "Draw-out, electrically operated power circuit breaker"), verdict="complies", truth="complies"),
 dict(c="2.3.B", spec="Feeder breakers shall be draw-out type.", m=True, t="feature", sub=("Feeder breakers", "Draw-out type"), verdict="complies", truth="complies"),
 dict(c="2.3.C", spec="Provide zone-selective interlocking between main and feeder breakers.", m=True, t="feature", sub=("Zone-selective interlocking", "Provided, main to feeder breakers"), verdict="complies", truth="complies"),
 dict(c="2.3.D", spec="Trip units shall be solid-state with long-time, short-time, instantaneous and ground-fault protection.", m=True, t="feature", sub=("Trip units", "Solid-state with long-time, short-time, instantaneous and ground-fault protection"), verdict="complies", truth="complies"),
 dict(c="2.4.A", spec="Provide a digital power meter on the main breaker.", m=True, t="feature", sub=("Metering", "Digital power meter on main breaker"), verdict="complies", truth="complies"),
 dict(c="2.4.B", spec="Current transformers shall have a 5 A secondary.", m=True, t="numeric", op="==", val="5 A", sub=("CT secondary", "5 A"), sv="5 A", truth="complies"),
 dict(c="2.4.C", spec="Control relays shall be Model CR-100 or equal.", m=True, t="text", oreq=True, sub=("Control relays", "Model CR-200"), verdict="unclear", truth="unclear"),
 dict(c="2.5.A", spec="Finish shall be ANSI 61 light gray.", m=True, t="feature", sub=("Finish", "Light gray powder coat"), verdict="complies", exc=True, truth="deviates"),  # vendor exception
 dict(c="2.5.B", spec="Bus insulation shall not contain asbestos.", m=True, t="feature", neg=True, sub=("Insulation", "Asbestos-free"), verdict="complies", truth="complies"),
 dict(c="2.5.C", spec="Wiring and terminations shall comply with Section 26 05 19.", m=True, t="text", xref=True, sub=None, truth="unclear"),
 dict(c="2.6.A", spec="Arc-flash maintenance switches should be provided on feeder breakers.", m=False, t="feature", sub=("Arc-flash maintenance switch", "Not offered in base scope"), verdict="deviates", truth="deviates"),
 dict(c="2.6.B", spec="Provide space heaters in each vertical section.", m=True, t="feature", sub=("Space heaters", "Provided, one per vertical section"), verdict="complies", truth="complies"),
 dict(c="2.7.A", spec="Submit a certified factory test report.", m=True, t="deliverable", sub=None, truth="missing"),
 dict(c="2.7.B", spec="Submit a seismic qualification certificate for the installation location.", m=True, t="deliverable", sub=None, truth="missing"),
 dict(c="2.7.C", spec="Submit operation and maintenance manuals before shipment.", m=True, t="deliverable", sub=("O&M manuals", "Submitted with this package, tab 9"), verdict="complies", truth="complies"),
 dict(c="2.7.D", spec="Submit shop drawings showing one-line diagram, elevations and plan.", m=True, t="deliverable", sub=("Shop drawings", "Submitted, drawings 1 to 6"), verdict="complies", truth="complies"),
]
EXCEPTION = "Exception: finish colour will be RAL 7035 light grey in lieu of ANSI 61 light gray."


def spec_md():
    out = ["# SECTION 26 13 00 - LOW-VOLTAGE SWITCHGEAR", "", FOOT, "", "## PART 2 - PRODUCTS", ""]
    last = ""
    for d in DEFS:
        sec = ".".join(d["c"].split(".")[:2])
        if sec != last:
            out += [f"### {sec}", ""]; last = sec
        out.append(f"{d['c']} {d['spec']}")
    return "\n".join(out) + "\n"


def submittal_md():
    out = ["# Brightline Electric - Submittal BE-7781-S1, Low-Voltage Switchgear", "", FOOT, "", "## Technical data", ""]
    out += [f"| {d['sub'][0]} | {d['sub'][1]} |" for d in DEFS if d["sub"]]
    out += ["", "## Exceptions and clarifications", "", EXCEPTION, ""]
    return "\n".join(out)


def main():
    (D / "spec_section.md").write_text(spec_md())
    (D / "submittals").mkdir(exist_ok=True)
    (D / "submittals" / "submittal_brightline.md").write_text(submittal_md())
    gt_path = D / "ground_truth.json"
    gt = json.loads(gt_path.read_text())
    gt["compliance"] = {f"R-{i:03d}": d["truth"] for i, d in enumerate(DEFS, 1)}
    gt_path.write_text(json.dumps(gt, indent=1))
    print("wrote spec, submittal, ground truth:", len(DEFS), "requirements")


if __name__ == "__main__":
    main()
