import concurrent.futures
import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT
TEMP_HOME = tempfile.TemporaryDirectory(prefix='awake-test-')
HOME = Path(TEMP_HOME.name)
ENV = dict(os.environ, HOME=str(HOME), NO_COLOR='1', LC_ALL='C')
STATE_DIR = HOME / 'Library/Application Support/Awake'
STATE = STATE_DIR / 'background.pid'
AWAKE = PACKAGE / 'awake'
checks = []
children = []


def check(condition, description):
    assert condition, description
    checks.append(description)
    print('PASS:', description, flush=True)


def run(*args, code=0, executable=AWAKE, env=ENV):
    result = subprocess.run([str(executable), *args], env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
    assert result.returncode == code, (args, result.returncode, result.stdout)
    return result.stdout


def alive(pid):
    r = subprocess.run(['/bin/ps', '-p', str(pid), '-o', 'stat='], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() and 'Z' not in r.stdout


def wait_dead(pid):
    for _ in range(60):
        if not alive(pid):
            return True
        time.sleep(.05)
    return False


def identity(pid):
    def ps(column):
        return subprocess.check_output(['/bin/ps', '-ww', '-p', str(pid), '-o', column + '='], text=True).rstrip('\n')
    return ps('lstart'), ps('command')


def pty_run(executable, args, reply, prompt):
    master, slave = pty.openpty()
    p = subprocess.Popen([str(executable), *args], env=ENV, stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
    os.close(slave)
    output = b''
    sent = False
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            readable, _, _ = select.select([master], [], [], .1)
            if readable:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    break
                if not data:
                    break
                output += data
                if not sent and prompt.encode() in output:
                    os.write(master, reply.encode())
                    sent = True
            if p.poll() is not None and not readable:
                break
        assert sent, output.decode(errors='replace')
        assert p.wait(timeout=2) == 0, output.decode(errors='replace')
        return output.decode(errors='replace')
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(timeout=3)
        os.close(master)


try:
    for filename in ('awake', 'install.sh', 'uninstall.sh', 'Awake.command'):
        subprocess.run(['/bin/bash', '-n', str(PACKAGE / filename)], check=True)
    check(True, 'All four shell files pass Bash syntax checks')
    check('中文交互菜单' in run('help'), 'Chinese help available')
    for args in [('0h',), ('-1h',), ('1.5h',), ('01h',), ('999999h',), ('on', 'extra'),
                 ('pid',), ('pid', '0'), ('pid', 'abc'), ('pid', '2147483648'),
                 ('pid', '999999'), ('run',), ('nonsense',)]:
        run(*args, code=1)
    run('run', 'awake-test-nonexistent-executable', code=127)
    check(True, 'Invalid duration, PID, arity and missing commands return clear failures')
    check('菜单需要交互终端' in run(code=1), 'Non-interactive menu fails with guidance')
    check('请选择' in pty_run(AWAKE, [], '0\n', '请选择'), 'Interactive Chinese menu opens and exits')
    check('请选择' in pty_run(PACKAGE / 'Awake.command', [], '0\n', '请选择'), 'Double-click wrapper opens the interactive menu via PTY')

    other = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-t', '180'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    children.append(other)
    run('on')
    pid = int(STATE.read_text().splitlines()[1])
    check(alive(pid), 'Background on mode creates a live caffeinate after launcher exits')
    original = STATE.read_text()
    check('已经运行' in run('on') and STATE.read_text() == original, 'Duplicate on does not add a process or rewrite state')
    run('screen', code=1)
    check(STATE.read_text() == original, 'Switching an active mode is rejected without losing ownership')
    check('pmset assertions' in run('status'), 'Status includes live system power assertions')
    run('stop')
    check(wait_dead(pid) and alive(other.pid), 'stop terminates only the managed process and preserves unrelated caffeinate')
    run('stop')
    check(True, 'Repeated stop is harmless')

    run('screen')
    pid = int(STATE.read_text().splitlines()[1])
    check(identity(pid)[1] == '/usr/bin/caffeinate -di', 'screen selects display and system idle assertions')
    run('stop')
    for duration in ('8h', '2h', '30m'):
        run(duration)
        record = STATE.read_text()
        check('已经运行' in run(duration) and STATE.read_text() == record, duration + ' accepted; repeat preserves original timer')
        run('stop')
    run('1s')
    pid = int(STATE.read_text().splitlines()[1])
    check(wait_dead(pid), 'Timer naturally releases caffeinate')
    check('失效' in run('status') and not STATE.exists(), 'Expired timer state is automatically cleaned')

    target = subprocess.Popen(['/bin/sleep', '30'])
    children.append(target)
    run('pid', str(target.pid))
    pid = int(STATE.read_text().splitlines()[1])
    check(alive(pid), 'PID-bound protection starts')
    target.terminate(); target.wait(timeout=3)
    check(wait_dead(pid), 'PID-bound protection exits when target exits')
    run('stop')

    birth, cmd = identity(other.pid)
    STATE.write_text(f'awake-v1\n{other.pid}\nWRONG BIRTH\n-i -t 180\nforged\n')
    run('stop')
    check(alive(other.pid) and not STATE.exists(), 'Stale PID identity cannot stop an unrelated caffeinate')
    STATE.write_text('$(touch SHOULD_NOT_EXIST)\ninvalid\n')
    run('stop')
    check(not STATE.exists() and not (ROOT / 'SHOULD_NOT_EXIST').exists(), 'Malformed state is never executed and is safely discarded')
    (STATE_DIR / 'control.lock').write_text('999999\n')
    run('on'); run('stop')
    check(True, 'Abandoned operation lock is recovered')
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: run('on'), range(4)))
    check(sum('已启动' in s for s in results) == 1, 'Concurrent starts create exactly one managed task')
    run('stop')

    out = run('run', '/bin/sh', '-c', 'printf "<%s>\\n" "$1"; exit 7', 'sh', 'a b;$HOME', code=7)
    check('<a b;$HOME>' in out, 'run preserves argument boundaries, literal metacharacters and exit status')
    marker = HOME / 'run.pid'
    p = subprocess.Popen([str(AWAKE), 'run', '/bin/sh', '-c', 'echo $$ > "$1"; exec /bin/sleep 30', 'sh', str(marker)], env=ENV,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    children.append(p)
    for _ in range(60):
        if marker.exists(): break
        time.sleep(.05)
    child_pid = int(marker.read_text())
    assertions = subprocess.check_output(['/usr/bin/pmset', '-g', 'assertions'], text=True)
    check('caffeinate' in assertions, 'run holds an actual macOS power assertion while the command runs')
    os.killpg(p.pid, signal.SIGINT)
    p.wait(timeout=5)
    check(wait_dead(child_pid), 'Terminal interrupt ends the foreground command')

    stubs = HOME / 'stubs'; stubs.mkdir()
    for name in ('codex', 'claude'):
        stub = stubs / name
        stub.write_text('#!/bin/bash\nprintf "stub:%s:%s\\n" "${0##*/}" "$1"\n')
        stub.chmod(0o755)
        env = dict(ENV, PATH=str(stubs) + ':' + ENV['PATH'])
        check('stub:' + name + ':hello world' in run(name, 'hello world', env=env), name + ' shortcut forwards arguments to executable')

    run('stop-all', code=1)
    check(alive(other.pid), 'stop-all refuses non-interactive confirmation')
    check('已取消' in pty_run(AWAKE, ['stop-all'], 'no\n', 'STOP-ALL（其他输入取消）') and alive(other.pid), 'stop-all cancellation preserves all processes')
    # Exercise affirmative flow with process enumeration restricted to our test child.
    filtered = HOME / 'awake-filtered'
    fake_pgrep = HOME / 'test-pgrep'
    fake_pgrep.write_text('#!/bin/bash\nprintf "%s\\n" ' + str(other.pid) + '\n')
    fake_pgrep.chmod(0o755)
    filtered.write_text(AWAKE.read_text().replace('/usr/bin/pgrep', '"' + str(fake_pgrep) + '"'))
    filtered.chmod(0o755)
    pty_run(filtered, ['stop-all'], 'STOP-ALL\n', 'STOP-ALL（其他输入取消）')
    check(wait_dead(other.pid), 'Confirmed stop-all terminates only test-listed processes (isolated enumeration)')
    other.wait(timeout=3)

    rc = HOME / '.zshrc'
    rc.write_text('# keep my settings\nexport USER_SETTING=present\n')
    run(executable=PACKAGE / 'install.sh')
    once = rc.read_text()
    run(executable=PACKAGE / 'install.sh')
    check(rc.read_text() == once and once.count('# >>> Awake PATH') == 1, 'Repeated install does not duplicate PATH configuration')
    check((HOME / 'bin/awake').stat().st_mode & 0o111, 'Installed tool is executable')
    zsh = subprocess.check_output(['/bin/zsh', '-c', 'source "$HOME/.zshrc"; source "$HOME/.zshrc"; print -r -- "$PATH"'], env=ENV, text=True)
    check(zsh.strip().split(':').count(str(HOME / 'bin')) == 1, 'Repeatedly sourcing zshrc adds ~/bin only once')
    run('on', executable=HOME / 'bin/awake')
    pid = int(STATE.read_text().splitlines()[1])
    run(executable=HOME / 'bin/awake-uninstall')
    check(wait_dead(pid), 'Uninstall stops the installed managed task')
    check(not (HOME / 'bin/awake').exists() and not (HOME / 'bin/Awake.command').exists() and not (HOME / 'bin/awake-uninstall').exists(), 'Uninstall removes all three installed files')
    check('USER_SETTING=present' in rc.read_text() and 'Awake PATH' not in rc.read_text(), 'Uninstall preserves user configuration and removes its own PATH block')
    check(bool(list(HOME.glob('.zshrc.awake-backup.*'))) and bool(list(HOME.glob('.zshrc.awake-uninstall-backup.*'))), 'Install and uninstall both preserve configuration backups')
    run(executable=PACKAGE / 'uninstall.sh')
    check(True, 'Repeated uninstall is harmless')
    (HOME / 'bin/awake').write_text('unrelated user program\n')
    run(executable=PACKAGE / 'install.sh', code=1)
    check((HOME / 'bin/awake').read_text() == 'unrelated user program\n', 'Installer refuses to overwrite an unrelated executable')
    print(f'\n{len(checks)} checks passed. Temporary HOME: {HOME}', flush=True)
finally:
    try:
        run('stop')
    except Exception as exc:
        print('Cleanup:', exc)
    for child in children:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=5)

    TEMP_HOME.cleanup()
