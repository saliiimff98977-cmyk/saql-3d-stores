"""Bounded subprocess execution for build steps.

This is damage limitation, NOT a sandbox: compiled product code still runs with
your user's rights and can read and write files or open network connections.
"""
import os, signal, subprocess, tempfile, time

POSIX = os.name == 'posix'
if POSIX:
    import resource

class BuildError(Exception):
    pass

def setting(name, default):
    value = os.getenv(name)
    if value is None: return default
    try: number = float(value)
    except ValueError: raise BuildError(name + ' must be a number')
    if not 0 < number < 1e9: raise BuildError(name + ' must be positive')
    return number

# Only these variables reach child processes; tokens and keys in the shell do not.
RUN_ENV = ('PATH', 'SYSTEMROOT', 'SYSTEMDRIVE', 'WINDIR', 'TEMP', 'TMP', 'TMPDIR', 'LD_LIBRARY_PATH')
COMPILER_ENV = RUN_ENV + ('COMSPEC', 'PATHEXT', 'HOME', 'USERPROFILE', 'LOCALAPPDATA', 'INCLUDE', 'LIB',
                          'LIBPATH', 'SDKROOT', 'DEVELOPER_DIR', 'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR')

def clean_env(names):
    return {k: v for k, v in os.environ.items() if k.upper() in names}

def run(command, *, what, cwd, env, timeout, max_output, data=None, max_file=None):
    """Return stdout of command. Raise BuildError on failure, timeout or oversize output."""
    memory = int(setting('SAQL_MAX_MEMORY_MB', 4096) * 1024 * 1024)
    def restrict():
        for kind, value in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, int(timeout) + 2),
                            (resource.RLIMIT_FSIZE, int(max_file or max_output)), (resource.RLIMIT_AS, memory)):
            try:
                hard = resource.getrlimit(kind)[1]
                if hard != resource.RLIM_INFINITY: value = min(value, hard)
                resource.setrlimit(kind, (value, value))
            except (ValueError, OSError):
                pass  # Not every POSIX system accepts every limit.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as inp:
        if data is not None:
            inp.write(data); inp.seek(0)
        try:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdout=out,
                                       stdin=inp if data is not None else subprocess.DEVNULL,
                                       start_new_session=POSIX, preexec_fn=restrict if POSIX else None)
        except OSError as error:
            raise BuildError(f'{what}: cannot start: {error}')
        deadline = time.monotonic() + timeout
        problem = None
        try:
            while process.poll() is None:
                if time.monotonic() > deadline: problem = f'timed out after {timeout:g}s'; break
                if os.fstat(out.fileno()).st_size > max_output: problem = 'output limit exceeded'; break
                time.sleep(.02)
        finally:
            if POSIX:  # Also removes children left behind by the process.
                try: os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError): pass
            elif process.poll() is None:
                process.kill()
            process.wait()
        if not problem and os.fstat(out.fileno()).st_size > max_output: problem = 'output limit exceeded'
        out.seek(0)
        if not problem and process.returncode:
            problem = f'exit code {process.returncode}'
            message = out.read(4000).decode('utf8', 'replace').strip()
            if message: problem += '\n' + message
        if problem: raise BuildError(f'{what}: {problem}')
        return out.read()
