"""Offline, resource-guarded reproduction of the fixed proposal matrix."""
import argparse,csv,datetime,hashlib,json,os,platform,subprocess,sys,threading,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CORE=[('web-Google','data/raw/web-Google.txt',875713,8644102),('R-MAT','data/synthetic/rmat-s16-ef8-seed42.txt',65536,955627)]
EXTRA=[('roadNet-CA','data/raw/roadNet-CA.txt'),('com-DBLP','data/raw/com-dblp.ungraph.txt'),('soc-Epinions1','data/raw/soc-Epinions1.txt'),('uniform','data/synthetic/uniform-s16-ef8-seed42.txt')]
ENV=os.environ|{'OMP_DYNAMIC':'false','OMP_PROC_BIND':'true','OMP_PLACES':'cores','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'4'}
CURRENT_RUN=None

def project_revision():
    """Preserve provenance when running a source archive without .git."""
    revision_file = ROOT/'SOURCE_REVISION.txt'
    if revision_file.exists():
        return revision_file.read_text().strip()
    try:
        return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return 'unversioned-source; see source_sha256'

def guest_snapshot():
    mem={line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()}
    vm={line.split()[0]:int(line.split()[1]) for line in Path('/proc/vmstat').read_text().splitlines()}
    supplies=list(Path('/sys/class/power_supply').glob('*/online'))
    return {'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'available_kib':mem['MemAvailable'],'swap_used_kib':mem['SwapTotal']-mem['SwapFree'],'pswpin':vm['pswpin'],'pswpout':vm['pswpout'],'ac_online':any(p.read_text().strip()=='1' for p in supplies),'load1':os.getloadavg()[0]}

def host_snapshot():
    powershell=Path('/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe')
    if not powershell.exists():return {'available_kib':None,'platform':'native Linux'}
    command='$memorySnapshot=Get-CimInstance Win32_OperatingSystem; [pscustomobject]@{available_kib=$memorySnapshot.FreePhysicalMemory;total_kib=$memorySnapshot.TotalVisibleMemorySize} | ConvertTo-Json -Compress'
    return json.loads(subprocess.check_output([str(powershell),'-NoProfile','-Command',command],text=True).strip())

def execute(command,log):
    with log.open('w') as stream:
        process=subprocess.Popen(command,cwd=ROOT,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in process.stdout:
            stream.write(line);stream.flush();print(line,end='',flush=True)
        code=process.wait()
    if code:raise RuntimeError(f'Command failed ({code}); see {log}')

def sha256(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()

def main():
    global CURRENT_RUN
    parser=argparse.ArgumentParser();parser.add_argument('--output');parser.add_argument('--extended-validation',action='store_true');parser.add_argument('--allow-battery',action='store_true');args=parser.parse_args()
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=ROOT/(args.output or f'results/benchmarks/{stamp}')
    out.mkdir(parents=True,exist_ok=False)
    CURRENT_RUN=out
    manifest={'started_utc':stamp,'platform':platform.platform(),'environment':{k:ENV[k] for k in ['OMP_DYNAMIC','OMP_PROC_BIND','OMP_PLACES','OMP_NUM_THREADS']},'source_seed':42,'order_seed':20261203,'cooldown_ms':15,'battery_allowed':args.allow_battery,'git_commit_before_run':project_revision(),'inputs':{},'run_status':'in_progress'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    for kind in ['release','debug']:
        execute(['cmake','-S','.','-B',f'build/{kind}',f'-DCMAKE_BUILD_TYPE={kind.title()}'],out/f'configure-{kind}.log')
        execute(['cmake','--build',f'build/{kind}','--parallel','2'],out/f'build-{kind}.log')
        execute(['ctest','--test-dir',f'build/{kind}','--output-on-failure'],out/f'tests-{kind}.log')
    execute(['lscpu'],out/'lscpu.txt')
    execute(['g++','--version'],out/'compiler.txt')
    execute(['bash','-lc','OMP_DISPLAY_AFFINITY=true build/release/openmp_hello 4'],out/'affinity.txt')
    manifest['source_sha256']={str(p.relative_to(ROOT)):sha256(p) for folder in ['src','include','tests','scripts'] for p in (ROOT/folder).glob('*') if p.is_file()}
    for name,relative,*counts in CORE+([(a,b) for a,b in EXTRA] if args.extended_validation else []):
        path=ROOT/relative
        if not path.exists():raise RuntimeError(f'Missing cached input {path}; no download attempted')
        host=host_snapshot();before=guest_snapshot()
        if host.get('available_kib') is not None and host['available_kib']<768*1024:raise RuntimeError('Host has less than 768 MiB available; free memory and rerun into a new directory')
        if before['available_kib']<512*1024:raise RuntimeError('Guest has less than 512 MiB available')
        if not before['ac_online'] and not args.allow_battery:raise RuntimeError('AC power required for benchmarks; connect charger or explicitly use --allow-battery for preliminary timings')
        manifest['inputs'][name]={'file':relative,'sha256':sha256(path),'bytes':path.stat().st_size,'host_before':host,'guest_before':before}
        samples=[];finished=threading.Event()
        def monitor():
            while not finished.is_set():samples.append(guest_snapshot());finished.wait(1)
        thread=threading.Thread(target=monitor,daemon=True);thread.start()
        command=['build/release/graph_bench','--input',relative,'--name',name,'--output',str(out/name)]
        if not counts:command+=['--mode','validate']
        try:execute(command,out/f'{name}.log')
        finally:
            finished.set();thread.join();samples.append(guest_snapshot())
            with (out/f'{name}-resources.csv').open('w',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=samples[0]);writer.writeheader();writer.writerows(samples)
        after=guest_snapshot();metadata=json.loads((out/name/'metadata.json').read_text())
        manifest['inputs'][name]['guest_after']=after
        manifest['inputs'][name]['host_after']=host_snapshot()
        if counts and [metadata['vertices'],metadata['arcs']]!=counts:raise RuntimeError(f'{name}: normalized counts disagree with audited inputs')
        if counts and (metadata['measured_runs']!=330 or metadata['warmups']!=66):raise RuntimeError('Incomplete experiment matrix')
        if any(s['pswpin']!=before['pswpin'] or s['pswpout']!=before['pswpout'] for s in samples):raise RuntimeError('Swapping occurred; results retained but batch is invalid')
        if not args.allow_battery and not all(s['ac_online'] for s in samples):raise RuntimeError('AC disconnected; results retained but batch is invalid')
        (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    manifest['run_status']='complete';manifest['completed_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    (ROOT/'results/latest-benchmark.txt').write_text(str(out.relative_to(ROOT))+'\n')
    analysis=ROOT/'scripts/analyze_results.py'
    if analysis.exists():execute([sys.executable,str(analysis),str(out)],out/'analysis.log')
    print(f'COMPLETE: {out}',flush=True)

if __name__=='__main__':
    try:main()
    except Exception as error:
        if CURRENT_RUN is not None and (CURRENT_RUN/'manifest.json').exists():
            failed=json.loads((CURRENT_RUN/'manifest.json').read_text())
            failed['run_status']='failed';failed['failure_reason']=str(error)
            (CURRENT_RUN/'manifest.json').write_text(json.dumps(failed,indent=2))
        raise
