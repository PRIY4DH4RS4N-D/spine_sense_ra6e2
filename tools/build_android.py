"""Build the single Wi-Fi WebView app with native voice and haptics."""
from pathlib import Path
import json,os,shutil,subprocess,zipfile
ROOT=Path(__file__).resolve().parent.parent
ANDROID=ROOT/'android'; OUT=ANDROID/'build'
def run(args): subprocess.run([str(a) for a in args],check=True)
def main():
    OUT.mkdir(exist_ok=True); classes=OUT/'classes';classes.mkdir(exist_ok=True)
    java=Path(os.environ['JAVA_HOME'])/'bin'
    tools=next((Path(os.environ['ANDROID_SDK_ROOT'])/'build-tools').rglob('aapt2.exe')).parent
    platform=next((Path(os.environ['ANDROID_SDK_ROOT'])/'platforms').rglob('android.jar'))
    assets=ANDROID/'assets';assets.mkdir(exist_ok=True)
    for p in (ROOT/'web').rglob('*'):
        if p.is_file() and p.suffix in ('.js','.html','.css','.txt','.json','.svg'):
            target=assets/p.relative_to(ROOT/'web');target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
    sources=list((ANDROID/'src').rglob('*.java'))
    run([java/'javac.exe','--release','8','-encoding','UTF-8','-classpath',platform,'-d',classes,*sources])
    jar=OUT/'classes.jar';run([java/'jar.exe','cf',jar,'-C',classes,'.'])
    # Invoke D8 directly so paths with spaces are unambiguous on Windows.
    run([java/'java.exe','-cp',tools/'lib/d8.jar','com.android.tools.r8.D8','--lib',platform,'--min-api','26','--output',OUT,jar])
    unsigned=OUT/'SpineLink-unsigned.apk'
    resources=OUT/'resources';resources.mkdir(exist_ok=True)
    run([tools/'aapt2.exe','compile','--dir',ANDROID/'res','-o',resources])
    compiled=[arg for p in resources.glob('*.flat') for arg in ('-R',p)]
    run([tools/'aapt2.exe','link','-I',platform,'--manifest',ANDROID/'AndroidManifest.xml','-A',assets,'-o',unsigned,'--auto-add-overlay',*compiled])
    with zipfile.ZipFile(unsigned,'a',compression=zipfile.ZIP_DEFLATED) as z:z.write(OUT/'classes.dex','classes.dex')
    aligned=OUT/'SpineLink-aligned.apk';run([tools/'zipalign.exe','-f','4',unsigned,aligned])
    key=ANDROID/'debug.keystore'
    if not key.exists():run([java/'keytool.exe','-genkeypair','-keystore',key,'-storepass','android','-keypass','android','-alias','spinelink','-keyalg','RSA','-keysize','2048','-validity','10000','-dname','CN=SpineLink Local Debug'])
    apk=OUT/'SpineSense.apk'
    run([java/'java.exe','-jar',tools/'lib/apksigner.jar','sign','--ks',key,'--ks-key-alias','spinelink','--ks-pass','pass:android','--key-pass','pass:android','--out',apk,aligned])
    run([java/'java.exe','-jar',tools/'lib/apksigner.jar','verify',apk])
    print('APK ready:',apk)
if __name__=='__main__': main()
