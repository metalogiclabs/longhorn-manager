"""Replay contract checks over captured native observations; Go is run separately."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

evidence=Path(__file__).resolve().parent
product=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
if out.exists(): raise ValueError('Use a fresh output directory')
if subprocess.check_output(['git','-C',product,'rev-parse','HEAD'],text=True).strip()!='e1e6d302491e9925394baea70d946466cc572220':
    raise ValueError('Unexpected MathGraph revision')
env=dict(os.environ,PYTHONPATH=str(product),PYTHONDONTWRITEBYTECODE='1')
witness=evidence/'native_receipt_observer.py'
witness.chmod(witness.stat().st_mode | 0o100)
def run_variant(name,with_restart,transitions=(('master',1),('5243-rebased',1),('metalogic',1),('both',0))):
    subject=out/name/'subject'
    state=out/name/'state'
    spec=subject/'.mathgraph'
    spec.mkdir(parents=True)
    desc='Staging preserves a positive same-device probe and refuses initialization after an empty first-block read; first-use and mapped-device controls remain available.'
    if with_restart:desc='First initialization is allowed; previous initialization survives a fresh node server.'
    expected={'new-volume':1,'restart-recognized-format':0,'restart-first-observation-recognized':0,
              'restart-second-observation-recognized':0,'restart-read-only':0,'restart-inner-read-error':0,'restart-outer-read-error':0}
    expected['restart-first-block-no-data']=0
    expected['encrypted-empty-inner-filesystem']=1
    if with_restart: expected['restart-no-recognized-format']=0
    (spec/'claim-dependencies.json').write_text(json.dumps({'version':1,'claims':{'preserve':desc},'routes':[{'conclusion':'preserve','inputs':['native-rows.json']}]},indent=2))
    (spec/'casebook.json').write_text(json.dumps({'version':1,'claims':{'preserve':{k:{'input':k,'expected':v} for k,v in expected.items()}}},indent=2))
    def select(variant):
        rows = json.loads((evidence/'results.json').read_text())[variant]
        (subject/'native-rows.json').write_text(json.dumps(rows))
    def invoke(label,code,*args):
        command=[sys.executable,'-m','mathgraph_check.codex_hook',*args,'--state',str(state)]
        run=subprocess.run(command,cwd=subject,env=env,text=True,capture_output=True)
        (out/name/(label+'.log')).write_text(run.stdout+run.stderr)
        if code is not None and run.returncode!=code:
            raise RuntimeError((label,run.returncode,run.stdout,run.stderr))
        return run
    select('both')
    adoption=invoke('adopt',None if with_restart else 0,'adopt','--root',str(subject),'--checker',str(witness),'--casebook','.mathgraph/casebook.json')
    if with_restart:
        assert adoption.returncode!=0 and 'baseline did not pass' in adoption.stdout+adoption.stderr
        assert 'restart-no-recognized-format' in adoption.stdout+adoption.stderr and '"passed":9' in (adoption.stdout+adoption.stderr).replace(' ','')
        print('full lifecycle claim: adoption refused; 9/10 cases passed')
        return
    for v,code in transitions:
        select(v)
        run=invoke(v,code,'gate','--session','longhorn')
        expected_passes={'master':7, '5243-rebased':8, 'metalogic':8, 'both':9}
        assert json.loads(run.stdout)['results']['preserve']['casebook']['passed']==expected_passes[v]
        print(v,json.loads(run.stdout)['results']['preserve']['casebook']['passed'],'/',len(expected))
    run=invoke('audit',0,'audit','--session','longhorn')
    print('audit',json.loads(run.stdout)['status'])

if __name__=='__main__':
    run_variant('same-stage',False)
    run_variant('across-restart',True)
