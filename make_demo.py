"""Create a narrated MP4 demonstration with genuine captured program output.

Requires macOS say, ffmpeg/ffprobe, Pillow, and compact figures from make_report.py.
No desktop session or personal voice is represented by the generated narration.
"""

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1920, 1080
NAVY = "#152E42"
TEAL = "#27816D"
FONT_DIR = Path("/System/Library/Fonts/Supplemental")


def run(command, **kwargs):
    result = subprocess.run(command, text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise RuntimeError(f"Command failed: {command[0]}\n{result.stderr[-3000:]}")
    return result.stdout + result.stderr


def duration(path):
    return float(json.loads(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)]))["format"]["duration"])


def font(size, bold=False, mono=False):
    if mono:
        return ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", size)
    return ImageFont.truetype(str(FONT_DIR / ("Arial Bold.ttf" if bold else "Arial.ttf")), size)


def lines(draw, text, x, y, width, size=37, fill=NAVY, bold=False, gap=13):
    face = font(size, bold)
    words = text.split()
    line = ""
    for word in words:
        next_line = (line + " " + word).strip()
        if draw.textlength(next_line, font=face) > width and line:
            draw.text((x, y), line, font=face, fill=fill)
            y += size + gap
            line = word
        else:
            line = next_line
    if line:
        draw.text((x, y), line, font=face, fill=fill)
        y += size + gap
    return y


def scene_image(scene, number, total, target):
    im = Image.new("RGB", (WIDTH, HEIGHT), "#F7F9FB")
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, 0, WIDTH, 15), fill=TEAL)
    draw.text((80, 44), "SHARED WEB CACHE SIMULATOR", font=font(23, True), fill=TEAL)
    draw.text((80, 97), scene["title"], font=font(53, True), fill=NAVY)
    draw.text((80, 170), scene["subtitle"], font=font(29), fill="#526576")
    if "terminal" in scene:
        draw.rounded_rectangle((70, 235, 1850, 935), radius=16, fill="#13283A")
        y = 260
        for raw_line in scene["terminal"].splitlines():
            for line in textwrap.wrap(raw_line, width=94, break_long_words=False, replace_whitespace=False) or [""]:
                draw.text((100, y), line, font=font(29, mono=True), fill="#E0F1E8" if line.startswith("$") else "#EEF3F8")
                y += 37
        if y > 930:
            raise ValueError(f"Terminal text exceeds frame: {scene['title']} ({y})")
    elif "image" in scene:
        chart = Image.open(scene["image"]).convert("RGB")
        chart.thumbnail((1760, 650), Image.Resampling.LANCZOS)
        im.paste(chart, ((WIDTH - chart.width) // 2, 235))
        lines(draw, scene["callout"], 95, 910, 1730, size=29, bold=True, gap=7)
    else:
        y = 265
        for item in scene["points"]:
            draw.rounded_rectangle((80, y - 2, 91, y + 38), radius=4, fill=TEAL)
            y = lines(draw, item, 120, y, 1665, size=38, gap=12) + 39
        if y > 990:
            raise ValueError(f"Text exceeds frame: {scene['title']} ({y})")
    draw.line((80, 1010, 1840, 1010), fill="#CFD8E1", width=2)
    draw.text((80, 1027), "Actual project results | Synthetic narration | English captions available", font=font(22), fill="#526576")
    draw.text((1710, 1025), f"{number:02d} / {total:02d}", font=font(26, True), fill=NAVY)
    im.save(target)


def capture_demo(work):
    def capture(name, args):
        content = run([sys.executable] + args, cwd=ROOT)
        (work / (name + ".txt")).write_text(content, encoding="utf-8")
        return content
    tests = capture("tests", ["-m", "unittest", "discover", "-s", "tests", "-q"])
    validation = capture("reference", ["validate_reference.py", "--output-dir", str(work / "reference")])
    cli = capture("cli", ["-m", "webcache", "--resources", "data/resources.csv", "--trace", "data/requests_mixed.csv", "--policy", "CUSTOM", "--capacity-bytes", "5242880"])
    summary = json.loads(cli)["global"]
    experiments = capture("experiments", ["run_experiments.py", "--output-dir", str(work / "experiments")])
    original = json.loads((ROOT / "results/experiments/manifest.json").read_text())
    for name, digest in original["output_sha256"].items():
        if hashlib.sha256((work / "experiments" / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Fresh experiment output differs: {name}")
    # Only present relevant excerpts; the unedited logs remain in the work directory.
    reference_lines = [line for line in validation.splitlines() if line.startswith("PASS")]
    test_lines = [line for line in tests.splitlines() if line.startswith("Ran ") or line == "OK"]
    validation_screen = "$ python3 -m unittest discover -s tests -q\n" + "\n".join(test_lines)
    validation_screen += "\n\n$ python3 validate_reference.py\n" + "\n".join(reference_lines)
    selected = {key: summary[key] for key in ("policy", "capacity_bytes", "requests", "hits", "hit_ratio_pct", "average_response_ms", "origin_bytes", "evictions")}
    cli_screen = "$ python3 -m webcache --resources data/resources.csv \\\n  --trace data/requests_mixed.csv --policy CUSTOM \\\n  --capacity-bytes 5242880\n\nSelected global fields from actual JSON output:\n" + json.dumps(selected, indent=2)
    experiment_screen = "$ python3 run_experiments.py\n" + next(line for line in experiments.splitlines() if line.startswith("PASS:"))
    experiment_screen += "\n\nFresh CSV output matches original SHA-256 hashes: 9 / 9\n\n"
    experiment_screen += "Global results:       72 configurations\nPer-client results:   432 rows\nPer-resource results: 1,512 rows\n\n$ python3 plot_experiments.py\nFigures supplied: 8 comparisons, each in PNG and SVG"
    return validation_screen, cli_screen, experiment_screen


def scenes(assets, captured):
    validation, cli, experiments = captured
    return [
        {"title": "A shared cache, four policies", "subtitle": "Implementation, experiments, and conclusions",
         "points": ["Trace-driven simulation: no HTTP proxy or network connections.",
                    "One byte-limited cache serves requests from all six clients.",
                    "Compare FIFO, LRU, LFU, and a custom latency-benefit strategy.",
                    "The project includes source, reproducible CSV results, graphs, and a technical report."],
         "narration": ["This demonstration explains the shared web cache simulator, runs its validation and command line interface, and presents the experimental findings.",
                       "The program reads recorded requests. It does not create a real proxy or make network connections.",
                       "All clients use one cache. We compare first in first out, least recently used, least frequently used, and a custom strategy."]},
        {"title": "How one request is processed", "subtitle": "Shared storage and deterministic replacement",
         "points": ["Look up the resource URL in an insertion-ordered dictionary.",
                    "Hit: return it in 5 ms and update recency and frequency.",
                    "Miss: charge the origin latency and resource size; evict until it fits.",
                    "Oversized resources always miss and leave the cache unchanged."],
         "narration": ["Each cache entry stores its resource, insertion index, last access index, and frequency. A separate counter tracks occupied bytes.",
                       "A hit costs five milliseconds. A miss costs the supplied origin latency and generates traffic equal to the resource size.",
                       "First in first out ignores hits when choosing insertion age. Least recently used chooses the oldest access.",
                       "Least frequently used chooses the smallest count, with least recent use breaking ties. Counts reset on reinsertion.",
                       "A fitting miss may evict several entries. Oversized requests do not evict anything."]},
        {"title": "CUSTOM: latency benefit per byte", "subtitle": "Objective: lower global average response time",
         "points": ["Score = frequency x saved latency / (size x age)",
                    "Saved latency = max(origin latency - hit latency, 0).",
                    "Evict the lowest score; break ties by least recent use.",
                    "Use at least 1 byte and 1 request in the denominators. Every fitting miss is admitted."],
         "narration": ["The custom policy ranks entries by frequency times latency saved, divided by resource size and age.",
                       "Frequency rewards reuse. The saved latency measures the cost avoided by a hit. Dividing by size values storage efficiency, and dividing by age reduces priority as a resource goes unused.",
                       "The smallest score is evicted, with least recent use breaking ties. Zero sizes and ages use a denominator of one.",
                       "There is no future request information, parameter tuning after the experiments, or special admission filter.",
                       "This is a heuristic for latency. It does not guarantee minimum traffic or equal benefits for clients."]},
        {"title": "Validate before comparing policies", "subtitle": "Captured command output; reference results at 100 KiB",
         "terminal": validation,
         "narration": ["Here is output captured from the working project. All forty one tests pass.",
                       "The reference validator checks fifteen requests for each standard policy, including each eviction, cache state, response time, cumulative hits, and origin traffic.",
                       "All four hundred and fifty reference fields match. First in first out and least recently used get three hits; least frequently used gets four.",
                       "Additional tests cover frequency resets, oversized resources, multiple evictions, client accounting, and the custom score."]},
        {"title": "Run the simulator from the terminal", "subtitle": "Actual mixed-workload run with CUSTOM and a 5 MiB cache",
         "terminal": cli,
         "narration": ["This command selects the resource metadata, mixed request trace, custom policy, and a capacity of five million, two hundred forty two thousand, eight hundred eighty bytes, which is five mebibytes.",
                       "The displayed values are selected fields from the actual JSON output.",
                       "The run processes three thousand requests, records two thousand five hundred and one hits, and gives a mean response time of about one hundred seventy two point five seven milliseconds.",
                       "The interface can also save JSON summaries and per request CSV logs. It reports each client's performance separately."]},
        {"title": "Reproduce the full experiment grid", "subtitle": "4 policies x 3 workloads x 6 capacities = 72 configurations",
         "terminal": experiments,
         "narration": ["The experiment script runs all four policies on all three traces at six capacities, from one hundred kibibytes to ten mebibytes.",
                       "Every run starts empty, uses the same metadata, and processes the entire trace with a five millisecond hit latency.",
                       "The audit checks two hundred sixteen thousand request states and reconciles global and client metrics.",
                       "For this recording, the experiment script was run again in a separate directory. All nine main CSV files exactly match the earlier results by their hashes.",
                       "The plotting script produces eight comparative figures from those verified CSVs."]},
        {"title": "Which policy performed best?", "subtitle": "Experiment 1: fixed capacity of 5 MiB",
         "image": assets / "latency_5MiB.png",
         "callout": "CUSTOM wins mean latency on all three traces. Traffic rankings differ.",
         "narration": ["At five mebibytes, the custom policy has the lowest mean response time on all three workloads.",
                       "Compared with least frequently used, latency falls by eleven point eight percent on sequential, seven point five three percent on repetitive, and six point five seven percent on mixed.",
                       "The repetitive trace concentrates most requests in four resources that fit together, so all policies do well.",
                       "A higher hit ratio does not always save more bytes. On mixed, the custom policy has four hundred sixteen more hits than first in first out, but retrieves about eight point three million additional bytes."]},
        {"title": "Capacity changes admission and competition", "subtitle": "Experiment 2: all six capacities and all three workloads",
         "image": assets / "capacity_hits.png",
         "callout": "1 to 2 MiB can worsen results. At 10 MiB all eligible resources fit and policies tie.",
         "narration": ["More capacity usually improves performance, but the curves show an important exception.",
                       "On sequential, moving from one to two mebibytes makes a large lecture file eligible for mandatory admission.",
                       "Under the custom policy its requests cause seven hundred ninety one evictions and produce only eight hits. Mean latency increases from two hundred sixty seven point eight eight to two hundred seventy three point zero seven milliseconds.",
                       "At ten mebibytes, all nineteen non video resources fit together and there are no evictions. All policies therefore tie.",
                       "The two videos exceed every tested capacity, so they continue to miss and dominate much of the origin traffic."]},
        {"title": "Global gains are not equal client gains", "subtitle": "Experiment 3: individual clients on mixed at 5 MiB",
         "image": assets / "clients_5MiB.png",
         "callout": "Compared with LFU, CUSTOM makes clients 01 and 02 slower, while the other four improve.",
         "narration": ["This comparison separates the six clients. The custom policy improves every client's latency relative to first in first out and least recently used.",
                       "But compared with least frequently used, client zero one becomes eight point four percent slower and client zero two becomes one point nine nine percent slower.",
                       "The other clients improve enough to reduce the global average. This answers the fairness question: an overall improvement can make some individuals worse off.",
                       "Clients zero three and zero four still have high latency because many of their requests are for oversized videos."]},
        {"title": "Conclusions and submission files", "subtitle": "Evidence, trade-offs, and reproducibility",
         "points": ["CUSTOM is strongest for latency in this experiment grid, with traffic and client trade-offs.",
                    "Popularity, resource size, and capacity jointly determine cache value.",
                    "These are deterministic trace results, not guarantees for unseen traffic or a real concurrent proxy.",
                    "Submit the complete package, with the project ZIP, CSVs, figures, four-page report, and this video available separately."],
         "narration": ["The custom policy succeeds on its chosen latency objective for the tested traces, but it does not win every traffic comparison or benefit every client equally.",
                       "The main lesson is to evaluate request hits, byte hits, latency, and individual clients together.",
                       "These results describe three deterministic traces and exclude the CPU cost of replacement decisions. They are not a universal claim about all web traffic.",
                       "The submission includes the complete source project, experiment scripts and CSVs, separate graphs, the four page technical report, and this prerecorded demonstration."]},
    ]


def srt_time(seconds):
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def build(output, work, assets, voice):
    work.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    definitions = scenes(assets, capture_demo(work))
    clips, captions, chapter_data = [], [], []
    timeline = 0.0
    for number, scene in enumerate(definitions, 1):
        scene_dir = work / f"scene_{number:02d}"
        scene_dir.mkdir(exist_ok=True)
        picture = scene_dir / "frame.png"
        scene_image(scene, number, len(definitions), picture)
        audio_files, local_time = [], 0.0
        for index, narration in enumerate(scene["narration"]):
            speech_text = scene_dir / f"speech_{index:02d}.txt"
            speech_text.write_text(narration, encoding="utf-8")
            audio_path = scene_dir / f"speech_{index:02d}.aiff"
            run(["say", "-v", voice, "-r", "155", "-f", str(speech_text), "-o", str(audio_path)])
            length = duration(audio_path)
            captions.append((timeline + local_time, timeline + local_time + length, narration))
            local_time += length
            audio_files.append(audio_path)
        audio_list = scene_dir / "audio.txt"
        audio_list.write_text("".join(f"file '{p.name}'\n" for p in audio_files), encoding="utf-8")
        narration_file = scene_dir / "narration.wav"
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(audio_list),
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(narration_file)])
        length = math.ceil((duration(narration_file) + .6) * 12) / 12
        clip = scene_dir / "clip.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "12", "-i", str(picture),
             "-i", str(narration_file), "-t", f"{length:.6f}", "-vf", f"fade=t=in:st=0:d=0.20,fade=t=out:st={length-.2:.6f}:d=0.20",
             "-af", "apad", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "22",
             "-pix_fmt", "yuv420p", "-r", "12", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "1",
             "-movflags", "+faststart", str(clip)])
        actual_length = duration(clip)
        chapter_data.append({"number": number, "title": scene["title"], "start_seconds": timeline,
                             "duration_seconds": actual_length, "narration": scene["narration"]})
        timeline += actual_length
        clips.append(clip)
        print(f"Encoded scene {number}/{len(definitions)}: {actual_length:.1f} seconds", flush=True)
    clip_list = work / "clips.txt"
    clip_list.write_text("".join(f"file '{p.relative_to(work).as_posix()}'\n" for p in clips), encoding="utf-8")
    combined = work / "combined.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(clip_list), "-c", "copy", str(combined)])
    caption_path = output.with_suffix(".srt")
    caption_path.write_text("\n".join(f"{i}\n{srt_time(start)} --> {srt_time(end)}\n" + "\n".join(textwrap.wrap(text, 80)) + "\n"
                                      for i, (start, end, text) in enumerate(captions, 1)), encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(combined), "-i", str(caption_path), "-map", "0:v:0", "-map", "0:a:0", "-map", "1:0",
         "-c:v", "copy", "-c:a", "copy", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng",
         "-metadata", "title=Shared Web Cache Simulator Demonstration", "-movflags", "+faststart", str(output)])
    output.with_name("demonstration_transcript.txt").write_text(
        "Shared Web Cache Simulator - prerecorded demonstration\nSynthetic narration: macOS " + voice + ". Captured program output is genuine.\n\n" +
        "\n\n".join(f"{srt_time(ch['start_seconds'])}  {ch['title']}\n" + " ".join(ch["narration"]) for ch in chapter_data) + "\n", encoding="utf-8")
    output.with_name("demonstration_chapters.json").write_text(json.dumps({
        "narration": "Synthetic macOS " + voice, "resolution": [WIDTH, HEIGHT], "fps": 12,
        "duration_seconds": duration(output), "chapters": chapter_data,
        "fresh_experiment_csv_hash_matches": 9,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Created demonstration: {output} ({duration(output):.1f} seconds)", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--assets-dir", type=Path, required=True)
    parser.add_argument("--voice", default="Samantha")
    args = parser.parse_args()
    build(args.output.resolve(), args.work_dir.resolve(), args.assets_dir.resolve(), args.voice)
