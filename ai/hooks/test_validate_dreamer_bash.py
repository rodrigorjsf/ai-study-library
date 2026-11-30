import json
import os
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parent / "validate-dreamer-bash.sh"
PROJECTS = Path.home() / ".claude" / "projects"


def decide(command):
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/"})
    result = subprocess.run(["bash", str(HOOK)], input=payload, capture_output=True, text=True,
                            env={**os.environ})
    return result.returncode, result.stderr


bounded = f"/usr/bin/grep -rn -E 'triage.{{0,30}}cap' {PROJECTS}"
assert decide(bounded)[0] == 0, decide(bounded)
assert decide(f"grep -rn triage {PROJECTS}")[0] == 0
assert decide("/usr/bin/grep -rn triage /etc")[0] == 2
assert decide("/usr/bin/grep --exclude=x triage " + str(PROJECTS))[0] == 2
assert decide(f"/bin/grep -rn triage {PROJECTS}")[0] == 2
code, err = decide("cat /etc/passwd")
assert code == 2 and "/usr/bin/grep" in err, err

print("ok")
