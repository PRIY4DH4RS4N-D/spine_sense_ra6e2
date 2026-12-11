package com.spinelab.wifi;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import android.graphics.Color;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.util.Log;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import org.json.*;

/** One canonical SpineSense app. Real Wi-Fi viewer, native voice and export. */
public class MainActivity extends Activity {
 final Handler handler=new Handler(Looper.getMainLooper());
 WebView web;LinearLayout offlineView;boolean alive=true,loadFailed=false;volatile boolean voiceReady=false;TextToSpeech tts;
 String endpoint="http://192.168.1.2:8088/",exportText="";
 final Runnable retryConnection=()->{if(alive&&web!=null)web.loadUrl(endpoint);};
 final Runnable connectionTimeout=()->{if(alive&&web!=null){web.stopLoading();connectionFailed();}};
 @Override public void onCreate(Bundle state){
  super.onCreate(state);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  getWindow().setStatusBarColor(Color.rgb(253,253,241));getWindow().setNavigationBarColor(Color.rgb(253,253,241));
  getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
  endpoint=getPreferences(0).getString("endpoint",endpoint);
  LinearLayout root=new LinearLayout(this);root.setOrientation(1);root.setBackgroundColor(Color.rgb(253,253,241));
  root.setOnApplyWindowInsetsListener((v,in)->{v.setPadding(in.getSystemWindowInsetLeft(),in.getSystemWindowInsetTop(),in.getSystemWindowInsetRight(),in.getSystemWindowInsetBottom());return in;});
  FrameLayout content=new FrameLayout(this);root.addView(content,new LinearLayout.LayoutParams(-1,-1));
  web=new WebView(this);web.setVisibility(View.INVISIBLE);content.addView(web,new FrameLayout.LayoutParams(-1,-1));
  offlineView=makeOfflineView();content.addView(offlineView,new FrameLayout.LayoutParams(-1,-1));setContentView(root);
  WebView.setWebContentsDebuggingEnabled(true);web.getSettings().setJavaScriptEnabled(true);web.getSettings().setDomStorageEnabled(true);web.getSettings().setAllowFileAccess(false);web.getSettings().setAllowContentAccess(false);
  web.setWebChromeClient(new WebChromeClient(){@Override public boolean onConsoleMessage(ConsoleMessage m){Log.d("SpineSense",m.message()+" @"+m.lineNumber());return true;}});
  web.setWebViewClient(new WebViewClient(){
   @Override public void onPageStarted(WebView v,String url,android.graphics.Bitmap icon){loadFailed=false;showLoading();handler.removeCallbacks(retryConnection);handler.removeCallbacks(connectionTimeout);handler.postDelayed(connectionTimeout,8000);}
   @Override public void onPageFinished(WebView v,String url){if(!loadFailed&&sameOrigin(url)){handler.removeCallbacks(connectionTimeout);web.setVisibility(View.VISIBLE);offlineView.setVisibility(View.GONE);}}
   @Override public void onPageCommitVisible(WebView v,String url){if(sameOrigin(url)&&!loadFailed){handler.removeCallbacks(connectionTimeout);web.setVisibility(View.VISIBLE);offlineView.setVisibility(View.GONE);}}
   @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return !sameOrigin(r.getUrl().toString());}
   @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame())connectionFailed();}
   @Override public void onReceivedHttpError(WebView v,WebResourceRequest r,WebResourceResponse response){if(r.isForMainFrame()&&response.getStatusCode()>=400)connectionFailed();}
  });
  tts=new TextToSpeech(this,result->{if(result==TextToSpeech.SUCCESS){handler.post(()->{if(tts!=null){int support=tts.setLanguage(Locale.US);voiceReady=support>=TextToSpeech.LANG_AVAILABLE;tts.setSpeechRate(.95f);}});}});
  tts.setOnUtteranceProgressListener(new UtteranceProgressListener(){
   @Override public void onStart(String id){voiceStatus("speaking");}
   @Override public void onDone(String id){voiceStatus("completed");}
   @Override public void onError(String id){voiceStatus("error");}
  });
  web.addJavascriptInterface(new Object(){
   @JavascriptInterface public boolean smartConsoleInstalled(){try{getPackageManager().getPackageInfo("com.diasemi.smartconsole",0);return true;}catch(Exception e){return false;}}
   @JavascriptInterface public void openSmartConsole(){handler.post(()->{Intent intent=getPackageManager().getLaunchIntentForPackage("com.diasemi.smartconsole");if(intent!=null)startActivity(intent);else Toast.makeText(MainActivity.this,"Install Renesas SmartConsole to use a compatible SPS/CodeLess BLE device",Toast.LENGTH_LONG).show();});}
   @JavascriptInterface public void configure(){handler.post(()->showConnection());}
   @JavascriptInterface public boolean voiceAvailable(){return voiceReady;}
   @JavascriptInterface public void speak(String text){handler.post(()->{if(voiceReady&&tts!=null)tts.speak(text.substring(0,Math.min(600,text.length())),TextToSpeech.QUEUE_FLUSH,null,"spinesense-cue");});}
   @JavascriptInterface public void haptic(){handler.post(()->{Vibrator v=(Vibrator)getSystemService(VIBRATOR_SERVICE);if(v!=null&&v.hasVibrator())v.vibrate(VibrationEffect.createOneShot(12,45));});}
   @JavascriptInterface public void exportCsv(String text){if(text.length()>1500000)return;handler.post(()->{exportText=text;Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT);intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType("text/csv");intent.putExtra(Intent.EXTRA_TITLE,"SpineSense-session.csv");startActivityForResult(intent,40);});}
  },"SpineNative");
  String requested=getIntent().getStringExtra("server_url");open(requested==null?endpoint:requested);
  handler.post(new Runnable(){public void run(){if(!alive)return;web.evaluateJavascript("JSON.stringify({url:location.href,state:window.spineLab?window.spineLab.state:null,modelVisible:window.spineLab?window.spineLab.modelVisible:false,webgl:window.spineLab?window.spineLab.webgl:false,session:window.spineLab?window.spineLab.session:null,voiceAvailable:typeof SpineNative!=='undefined'&&SpineNative.voiceAvailable()})",value->{try{Object decoded=new JSONTokener(value).nextValue();if(decoded instanceof String){try(FileOutputStream out=openFileOutput("wifi_status.json",MODE_PRIVATE)){out.write(((String)decoded).getBytes(StandardCharsets.UTF_8));}}}catch(Exception ignored){}});handler.postDelayed(this,1000);}});
 }
 void showLoading(){web.setVisibility(View.INVISIBLE);offlineView.setVisibility(View.VISIBLE);offlineView.bringToFront();}
 void connectionFailed(){loadFailed=true;showLoading();handler.removeCallbacks(connectionTimeout);handler.removeCallbacks(retryConnection);handler.postDelayed(retryConnection,5000);}
 int dp(int value){return Math.round(value*getResources().getDisplayMetrics().density);}
 LinearLayout makeOfflineView(){
  LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setGravity(Gravity.CENTER_VERTICAL);box.setPadding(dp(30),dp(28),dp(30),dp(28));box.setBackgroundColor(Color.rgb(246,244,233));
  TextView brand=new TextView(this);brand.setText("SpineSense\nMOVEMENT STUDIO");brand.setTextSize(14);brand.setTextColor(Color.rgb(6,71,52));brand.setTypeface(null,android.graphics.Typeface.BOLD);box.addView(brand);
  TextView title=new TextView(this);title.setText("Your session is\nwaiting for its link.");title.setTextSize(32);title.setTypeface(null,android.graphics.Typeface.BOLD);title.setTextColor(Color.rgb(6,71,52));title.setPadding(0,dp(34),0,dp(16));box.addView(title);
  TextView copy=new TextView(this);copy.setText("Keep the board connected to the laptop by USB. Turn on the laptop Wi-Fi and connect it to your phone’s hotspot. Keep the viewer running.\n\nWe’ll retry automatically every 5 seconds. No live readings are shown while disconnected.");copy.setTextSize(14);copy.setLineSpacing(dp(4),1);copy.setTextColor(Color.rgb(112,132,99));box.addView(copy);
  Button retry=new Button(this);retry.setText("Retry connection");retry.setAllCaps(false);retry.setTextColor(Color.WHITE);android.graphics.drawable.GradientDrawable bg=new android.graphics.drawable.GradientDrawable();bg.setColor(Color.rgb(6,71,52));bg.setCornerRadius(dp(13));retry.setBackground(bg);LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,dp(50));rp.topMargin=dp(30);box.addView(retry,rp);retry.setOnClickListener(v->{handler.removeCallbacks(retryConnection);web.loadUrl(endpoint);});
  Button change=new Button(this);change.setText("Change laptop address");change.setAllCaps(false);change.setTextColor(Color.rgb(6,71,52));change.setBackgroundColor(Color.TRANSPARENT);LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(-1,dp(50));cp.topMargin=dp(10);box.addView(change,cp);change.setOnClickListener(v->showConnection());
  TextView note=new TextView(this);note.setText("USB board → laptop → hotspot Wi-Fi → this app\nDirect DA16600 wireless remains unverified.");note.setTextSize(11);note.setLineSpacing(dp(4),1);note.setTextColor(Color.rgb(139,157,128));note.setPadding(0,dp(24),0,0);box.addView(note);return box;
 }
 boolean sameOrigin(String url){try{Uri a=Uri.parse(endpoint),b=Uri.parse(url);return "http".equals(b.getScheme())&&a.getHost().equals(b.getHost())&&a.getPort()==b.getPort();}catch(Exception e){return false;}}
 @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);String requested=intent.getStringExtra("server_url");if(requested!=null)open(requested);}
 void voiceStatus(String state){try(FileOutputStream out=openFileOutput("voice_status.json",MODE_PRIVATE)){out.write(("{\"state\":\""+state+"\",\"at_ms\":"+System.currentTimeMillis()+"}").getBytes(StandardCharsets.UTF_8));}catch(Exception ignored){}}
 boolean privateAddress(String host){try{String[] p=host.split("\\.");if(p.length!=4)return false;int[] v=new int[4];for(int i=0;i<4;i++){v[i]=Integer.parseInt(p[i]);if(v[i]<0||v[i]>255)return false;}return v[0]==10||v[0]==192&&v[1]==168||v[0]==172&&v[1]>=16&&v[1]<=31;}catch(Exception e){return false;}}
 void open(String value){try{Uri u=Uri.parse(value);if(!"http".equals(u.getScheme())||!privateAddress(u.getHost()))throw new Exception();endpoint=value;getPreferences(0).edit().putString("endpoint",endpoint).apply();showLoading();handler.removeCallbacks(connectionTimeout);handler.postDelayed(connectionTimeout,8000);web.loadUrl(endpoint);}catch(Exception e){Toast.makeText(this,"Enter the laptop's local HTTP address",Toast.LENGTH_LONG).show();}}
 void showConnection(){EditText input=new EditText(this);input.setSingleLine(true);input.setInputType(17);input.setText(endpoint);input.setPadding(30,25,30,25);new AlertDialog.Builder(this).setTitle("Laptop Wi-Fi address").setMessage("Keep the board connected to the laptop by USB. Use the address printed by start_viewer.bat.").setView(input).setPositiveButton("Connect",(d,w)->open(input.getText().toString().trim())).setNegativeButton("Cancel",null).show();}
 @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==40&&result==RESULT_OK&&data!=null&&data.getData()!=null){try(OutputStream out=getContentResolver().openOutputStream(data.getData())){out.write(exportText.getBytes(StandardCharsets.UTF_8));Toast.makeText(this,"Session exported",Toast.LENGTH_SHORT).show();}catch(Exception e){Toast.makeText(this,"Could not save the CSV",Toast.LENGTH_LONG).show();}exportText="";}}
 @Override public void onBackPressed(){web.evaluateJavascript("document.getElementById('calibration-modal').hidden=true;document.querySelector('[data-tab=live]').click()",null);}
 @Override public void onDestroy(){alive=false;handler.removeCallbacksAndMessages(null);if(tts!=null){tts.stop();tts.shutdown();}web.destroy();super.onDestroy();}
}
