"""Windows local installer; no admin permissions, no network access."""
import sys,subprocess,pathlib,venv,os
ROOT=pathlib.Path(__file__).resolve().parent
def main():
 if sys.platform!='win32' or sys.version_info[:2]!=(3,14):raise SystemExit('Preview requires Windows x64 and Python 3.14 from python.org.')
 env=ROOT/'.venv';py=env/'Scripts'/'python.exe'
 if not py.exists():venv.EnvBuilder(with_pip=True).create(env)
 subprocess.run([str(py),'-m','pip','install','--no-index','--disable-pip-version-check','--find-links',str(ROOT/'wheelhouse'),'--require-hashes','-r',str(ROOT/'requirements.lock')],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','build.py'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','test_stack.py'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','secure_transfer.py','test'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','launcher.py','--test'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','nested_ui.py','--test'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','test_nested.py','--structural-only'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','test_grounded.py'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','test_protected.py'],check=True,cwd=ROOT)
 subprocess.run([str(py),'-B','test_portable_context_bridge.py'],check=True,cwd=ROOT)
 print('Installed and verified locally. Run Open.cmd. No external services started.')
if __name__=='__main__':main()

