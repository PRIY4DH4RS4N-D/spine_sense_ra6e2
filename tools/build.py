"""Build standalone RA6E2 firmware with the installed Arm GNU toolchain."""
from pathlib import Path
import hashlib, json, os, shutil, subprocess
ROOT=Path(__file__).resolve().parent.parent
FW=ROOT/'firmware'; OUT=FW/'build'
def main():
    OUT.mkdir(exist_ok=True)
    if not (FW/'src/network_config.h').exists():shutil.copyfile(FW/'src/network_config.example.h',FW/'src/network_config.h')
    gcc=os.environ.get('ARM_GCC')
    if not gcc:
        base=Path(os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Arm GNU Toolchain arm-none-eabi'
        candidates=list(base.glob('*/bin/arm-none-eabi-gcc.exe'))
        preferred=[p for p in candidates if '13.2' in str(p)]
        if not candidates: raise SystemExit('Install Arm GNU Toolchain arm-none-eabi, then rerun.')
        gcc=str((preferred or candidates)[0])
    bindir=Path(gcc).parent
    flags=['-mcpu=cortex-m33','-mthumb','-mfloat-abi=hard','-mfpu=fpv5-sp-d16','-std=gnu11','-O2','-g3','-ffunction-sections','-fdata-sections','-Wall','-Wextra']
    inc=['../embedded','src','src/SEGGER_RTT','ra/fsp/inc','ra/fsp/inc/api','ra/fsp/inc/instances','ra/arm/CMSIS_6/CMSIS/Core/Include','ra_gen','ra_cfg/fsp_cfg','ra_cfg/fsp_cfg/bsp']
    for p in inc: flags+=['-I',p]
    sources=list((FW/'ra/fsp/src/bsp/mcu/all').glob('*.c'))
    sources+=list((FW/'ra/fsp/src/bsp/mcu/ra6e2').glob('*.c'))
    sources+=list((FW/'ra/fsp/src/bsp/cmsis/Device/RENESAS/Source').glob('*.c'))
    sources+=list((FW/'ra/board/ra6e2_bgk').glob('*.c'))
    for driver in ('r_sci_i2c','r_sci_uart','r_ioport','r_dtc','r_icu','r_gpt'): sources+=[FW/f'ra/fsp/src/{driver}/{driver}.c']
    sources+=list((FW/'ra_gen').glob('*.c'))+list((FW/'src').glob('*.c'))
    sources += [ROOT/'embedded/spine_core.c']
    sources += [ROOT/'embedded/servo_policy.c']
    sources += [ROOT/'embedded/ml_guard.c']
    sources+=[FW/'src/SEGGER_RTT/SEGGER_RTT.c',FW/'src/SEGGER_RTT/SEGGER_RTT_printf.c']
    objects=[]
    for n,src in enumerate(sources):
        obj=OUT/f'{n}_{src.stem}.o'; objects.append(str(obj))
        result=subprocess.run([gcc,*flags,'-c',str(src),'-o',str(obj)],cwd=FW,capture_output=True,text=True)
        if result.returncode:
            print(result.stdout+result.stderr); raise SystemExit(result.returncode)
        if result.stderr: print(result.stderr)
    elf=OUT/'spine3mpu.elf'; hexfile=OUT/'spine3mpu.hex'
    subprocess.run([gcc,*flags,'-nostartfiles','--specs=nano.specs','--specs=nosys.specs','-T','spine3mpu.ld',f'-Wl,--gc-sections,-Map={OUT / "spine3mpu.map"}',*objects,'-lm','-o',str(elf)],cwd=FW,check=True)
    subprocess.run([str(bindir/'arm-none-eabi-objcopy.exe'),'-O','ihex',str(elf),str(hexfile)],check=True)
    symbols=subprocess.check_output([str(bindir/'arm-none-eabi-nm.exe'),str(elf)],text=True)
    address=next(int(line.split()[0],16) for line in symbols.splitlines() if line.endswith(' _SEGGER_RTT'))
    manifest={'device':'R7FA6E2BB','protocol':'MPU3_V1','rtt_address':hex(address),'hex_sha256':hashlib.sha256(hexfile.read_bytes()).hexdigest(),'compiler':subprocess.check_output([gcc,'--version'],text=True).splitlines()[0]}
    (OUT/'build.json').write_text(json.dumps(manifest,indent=2))
    subprocess.run([str(bindir/'arm-none-eabi-size.exe'),str(elf)],check=True)
    print('Firmware built:',hexfile,'RTT:',hex(address))
if __name__=='__main__': main()
