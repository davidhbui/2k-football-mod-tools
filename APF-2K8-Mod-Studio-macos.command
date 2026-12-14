#!/bin/bash
# APF 2K8 Mod Studio - macOS launcher (fixed).
#
# Same as APF-2K8-Mod-Studio.command with two fixes:
#
#   1. It does NOT set PYTHONNOUSERSITE=1. The stock launcher exports that,
#      which makes Python ignore the per-user site-packages directory -- which
#      is exactly where `pip3 install PyQt5 Pillow` installs on macOS, because
#      Apple's system Python is protected and Homebrew Python (PEP 668) pushes
#      pip to --user or a venv. The stock launcher therefore tells you to run a
#      command whose result it then refuses to see. That flag is harmless on
#      Linux, where install.sh uses distro packages (python3-pyqt5, python3-pil)
#      in system site-packages.
#
#   2. When an import fails it reports WHICH module failed, which interpreter
#      was used, and the real error, instead of always blaming PyQt5/Pillow.
set -u

studio_name="APF 2K8 Mod Studio"

pause_and_exit() {
    printf '\n%s\n' "Press Return to close this window."
    read -r _ || true
    exit "$1"
}

fail() {
    printf '%s could not start.\n\n%s\n' "$studio_name" "$1" >&2
    pause_and_exit 1
}

# Resolve this script's real directory, following symlinks (BSD readlink has no -f).
source_path=${BASH_SOURCE[0]}
while [ -h "$source_path" ]; do
    link_dir=$(cd -P -- "$(dirname -- "$source_path")" >/dev/null 2>&1 && pwd)
    source_path=$(readlink -- "$source_path")
    case $source_path in
        /*) ;;
        *) source_path="$link_dir/$source_path" ;;
    esac
done
app_root=$(cd -P -- "$(dirname -- "$source_path")" >/dev/null 2>&1 && pwd)

if [ -z "$app_root" ] || ! cd -- "$app_root"; then
    fail "The application folder could not be opened. Keep this launcher inside the extracted APF 2K8 Mod Studio folder."
fi

# Mod Studio needs Python 3.11 or newer: mod_editor/core/model.py does
# `from datetime import UTC`, and datetime.UTC was added in 3.11. The stock
# launcher only checks the MAJOR version, so on macOS it happily selects
# Apple's Command Line Tools Python 3.9 and then dies with a confusing
# "cannot import name 'UTC' from 'datetime'".
min_major=3
min_minor=11

python_bin=""
found_any=""
for candidate in \
    python3.14 python3.13 python3.12 python3.11 python3 python \
    /opt/homebrew/bin/python3.14 /opt/homebrew/bin/python3.13 \
    /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /opt/homebrew/bin/python3 \
    /usr/local/bin/python3.14 /usr/local/bin/python3.13 \
    /usr/local/bin/python3.12 /usr/local/bin/python3.11 /usr/local/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/Current/bin/python3
do
    command -v "$candidate" >/dev/null 2>&1 || continue
    ver=$("$candidate" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null) || continue
    [ -n "$ver" ] || continue
    found_any="${found_any}
  ${ver}  $("$candidate" -c 'import sys; print(sys.executable)' 2>/dev/null)"
    if "$candidate" -c "import sys; raise SystemExit(0 if sys.version_info[:2] >= ($min_major, $min_minor) else 1)" >/dev/null 2>&1; then
        python_bin=$candidate
        break
    fi
done

if [ -z "$python_bin" ]; then
    fail "Mod Studio needs Python ${min_major}.${min_minor} or newer, and none was found.

Interpreters found:${found_any:-
  (none)}

Install a newer Python, then re-run this launcher:
  brew install python@3.12
or download from https://www.python.org/downloads/

Afterwards install the GUI requirements for that interpreter:
  python3.12 -m pip install --user PyQt5 Pillow

(Only one line actually needs 3.11+: mod_editor/core/model.py does
 'from datetime import UTC'. Rewriting it to use timezone.utc would let the
 app run on 3.9, but that edits a tracked file and will conflict on pull.)"
fi

export PYTHONDONTWRITEBYTECODE=1
# NOTE: PYTHONNOUSERSITE is deliberately NOT set -- see the header comment.
export PYTHONPATH="$app_root${PYTHONPATH:+:$PYTHONPATH}"

venv_dir="$HOME/.apf2k8-mod-studio-venv"

# Does this interpreter have the GUI requirements?
has_deps() {
    "$1" -c 'from PyQt5 import QtWidgets; import PIL' >/dev/null 2>&1
}

# Homebrew's Python is PEP 668 "externally managed", so `pip install --user`
# is refused. A dedicated virtualenv is the supported route and cannot break
# the Homebrew installation. Create it once, reuse it forever.
if ! has_deps "$python_bin"; then
    if [ -x "$venv_dir/bin/python3" ] && has_deps "$venv_dir/bin/python3"; then
        python_bin="$venv_dir/bin/python3"
    else
        printf 'PyQt5 and Pillow are not available to %s.\n\n' "$("$python_bin" -c 'import sys; print(sys.executable)')"
        printf 'They can be installed into a private virtual environment at:\n  %s\n' "$venv_dir"
        printf 'This cannot affect your Homebrew or system Python.\n\n'
        printf 'Create it and install PyQt5 + Pillow now? [Y/n] '
        read -r reply || reply=""
        case "$reply" in
            [Nn]*)
                fail "Nothing was installed. To do it by hand:
  $python_bin -m venv \"$venv_dir\"
  \"$venv_dir/bin/pip\" install PyQt5 Pillow
then run this launcher again." ;;
        esac

        if [ ! -x "$venv_dir/bin/python3" ]; then
            printf '\nCreating virtual environment...\n'
            "$python_bin" -m venv "$venv_dir" || fail "Could not create the virtual environment at $venv_dir"
        fi
        printf 'Installing PyQt5 and Pillow (this may take a minute)...\n\n'
        "$venv_dir/bin/python3" -m pip install --upgrade pip >/dev/null 2>&1 || true
        if ! "$venv_dir/bin/python3" -m pip install PyQt5 Pillow; then
            fail "pip could not install PyQt5 and Pillow into $venv_dir

On Apple Silicon, if PyQt5 has no matching wheel, Homebrew's build works too:
  brew install pyqt@5 pillow
and then re-run this launcher."
        fi
        python_bin="$venv_dir/bin/python3"
        printf '\nDone.\n\n'
    fi
fi

# Final check: report exactly what is still missing, with the real error.
missing=""
for mod in "PyQt5.QtWidgets" "PIL" "mod_editor.apf_studio.gui"; do
    if ! err=$("$python_bin" -c "import $mod" 2>&1); then
        missing="${missing}
  - ${mod}
      ${err##*$'\n'}"
    fi
done

if [ -n "$missing" ]; then
    interp=$("$python_bin" -c 'import sys; print(sys.executable)' 2>/dev/null)
    fail "These imports failed using ${interp}:${missing}

If PyQt5 or Pillow are listed, install them into the virtual environment:
  \"$venv_dir/bin/pip\" install PyQt5 Pillow

If only mod_editor.apf_studio.gui is listed, this launcher is outside the
extracted Mod Studio folder."
fi

exec "$python_bin" -m mod_editor.apf_studio "$@"
