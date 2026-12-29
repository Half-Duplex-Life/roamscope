"""Native build and ZIP/checksum creation (no cross-compilation)."""
import argparse
import hashlib
import importlib.metadata as metadata
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def icon_files(folder, mac):
    """Original simple Wi-Fi diagnostic mark; no third-party artwork."""
    image = Image.new("RGBA", (1024, 1024))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((60, 60, 964, 964), radius=200, fill="#152a44")
    for box, width in [((160, 200, 864, 904), 72), ((276, 316, 748, 788), 68),
                       ((390, 430, 634, 674), 64)]:
        draw.arc(box, 225, 315, fill="#70dcdf", width=width)
    draw.ellipse((468, 630, 556, 718), fill="#ffffff")
    if mac:
        image.save(folder / "RoamScope.icns")
    else:
        image.save(folder / "RoamScope.ico", sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])


def notices(dest):
    """Retain upstream wheel license/notice files and Python runtime license."""
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", dest / "RoamScope-MIT.txt")
    for package in metadata.distributions():
        name = package.metadata["Name"] or "unknown"
        for f in package.files or []:
            if f.name.lower().startswith(("license", "copying", "notice", "copyright")):
                source = package.locate_file(f)
                if source.is_file():
                    # Use only safe filename components; wheel metadata can contain ../ paths.
                    import re
                    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
                    target = dest / safe_name / (hashlib.sha256(str(f).encode()).hexdigest()[:10] + "-" + f.name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
    # Python installers conventionally include LICENSE.txt; collect if present.
    for path in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE",
                 Path(sys.base_prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt"):
        if path.is_file():
            shutil.copy2(path, dest / "Python-LICENSE.txt")
            break
    (dest / "REVIEW.txt").write_text("Build-time inventory of available distribution notices. Review Python and Tcl/Tk license coverage, bundled binary notices and dependencies before public release.\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["Windows-x64", "macOS-arm64", "macOS-x86_64"])
    args = parser.parse_args()
    machine = platform.machine().lower()
    expected = {"Windows-x64": ("win32", ("amd64","x86_64")), "macOS-arm64": ("darwin", ("arm64",)),
                "macOS-x86_64": ("darwin", ("x86_64",))}[args.target]
    if sys.platform != expected[0] or machine not in expected[1]:
        raise SystemExit(f"Native runner architecture mismatch: {sys.platform} {machine}")
    scratch = ROOT / "build" / "roamscope-assets"
    scratch.mkdir(parents=True, exist_ok=True)
    mac = sys.platform == "darwin"
    icon_files(scratch, mac)
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
               "--name", "RoamScope", "--specpath", str(ROOT / "build"),
               "--hidden-import", "desktop", "--hidden-import", "matplotlib.backends.backend_agg",
               "--icon", str(scratch / ("RoamScope.icns" if mac else "RoamScope.ico"))]
    if mac:
        run("bash", "RoamScopeHelper/build.sh")
        command += ["--onedir", "--osx-bundle-identifier", "org.roamscope.desktop",
                    "--target-arch", machine]
    else:
        command += ["--onefile"]
    run(*command, str(ROOT / "desktop.py"))
    out = ROOT / "release"
    out.mkdir(exist_ok=True)
    stage = ROOT / "build" / "release-stage"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir()
    if mac:
        app = ROOT / "dist" / "RoamScope.app"
        helper_dir = app / "Contents" / "Helpers"
        helper_dir.mkdir(exist_ok=True)
        helper = helper_dir / "RoamScopeWiFiHelper.app"
        shutil.copytree(ROOT / "RoamScopeHelper" / helper.name, helper, symlinks=True)
        run("/usr/bin/codesign", "--force", "--sign", "-", str(helper))
        run("/usr/bin/codesign", "--force", "--sign", "-", str(app))
        run("/usr/bin/codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app))
        for binary in (app / "Contents/MacOS/RoamScope", helper / "Contents/MacOS/RoamScopeWiFiHelper"):
            run("/usr/bin/lipo", "-verify_arch", machine, str(binary))
        shutil.copytree(app, stage / app.name, symlinks=True)
        executable = stage / app.name / "Contents/MacOS/RoamScope"
    else:
        executable = stage / "RoamScope.exe"
        shutil.copy2(ROOT / "dist" / "RoamScope.exe", executable)
    # Smoke the staged executable, not merely source: Tk, native library/helper and reporting.
    marker = scratch / "smoke.json"
    marker.unlink(missing_ok=True)
    subprocess.run([str(executable), "--smoke-test", str(marker)], check=True, timeout=180)
    if not marker.is_file():
        raise SystemExit("Packaged smoke did not complete successfully")
    print(marker.read_text(), flush=True)
    notices(stage / "Third-party-notices")
    for doc in ("README.md", "LICENSE", "CHANGELOG.md", "VALIDATION.md", "KNOWLEDGE_ARTICLE.md",
                "docs/macOS_User_Guide.pdf", "docs/Windows_User_Guide.pdf", "docs/ARCHITECTURE.md",
                "docs/TROUBLESHOOTING.md", "docs/PLATFORM_MATRIX.md"):
        src = ROOT / doc
        if src.exists():
            target = stage / doc
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
    archive = out / f"RoamScope-{args.target}.zip"
    if mac:
        # ditto preserves executable modes, symlinks and app bundle structure.
        run("/usr/bin/ditto", "-c", "-k", "--sequesterRsrc", str(stage), str(archive))
    else:
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for file in sorted(stage.rglob("*")):
                if file.is_file():
                    z.write(file, file.relative_to(stage))
    with archive.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    (out / (archive.name + ".sha256")).write_text(f"{digest}  {archive.name}\n")
    print(archive, digest)


if __name__ == "__main__":
    main()
