package ai.nexora.mobile;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.webkit.*;
import android.widget.EditText;
import android.widget.Toast;

public final class MainActivity extends Activity {
    private static final String SERVER = "";
    private WebView browser;
    private String origin;
    private ValueCallback<Uri[]> upload;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        origin = SERVER.isEmpty() ? getPreferences(MODE_PRIVATE).getString("server", "") : SERVER;
        if (origin.isEmpty()) selectServer();
        else connect();
    }

    private void selectServer() {
        EditText address = new EditText(this);
        address.setHint("https://your-business.example");
        new AlertDialog.Builder(this)
            .setTitle("Your trusted Nexora HTTPS server")
            .setView(address)
            .setNegativeButton("Exit", (dialog, which) -> finish())
            .setPositiveButton("Connect", (dialog, which) -> {
                Uri uri = Uri.parse(address.getText().toString().trim());
                if (!"https".equals(uri.getScheme()) || uri.getHost()==null
                        || uri.getUserInfo()!=null || !uri.getAuthority().matches("[A-Za-z0-9.-]+(:[0-9]+)?")) {
                    selectServer();
                    return;
                }
                origin = "https://" + uri.getAuthority();
                getPreferences(MODE_PRIVATE).edit().putString("server",origin).apply();
                connect();
            }).show();
    }

    private boolean trusted(Uri uri) {
        return origin.equals("https://" + uri.getAuthority()) && "https".equals(uri.getScheme());
    }

    private void connect() {
        browser = new WebView(this);
        browser.setPadding(0, 70, 0, 50);
        setContentView(browser);
        WebSettings settings = browser.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptThirdPartyCookies(browser,false);
        browser.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
                return !trusted(req.getUrl());
            }
        });
        browser.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback,
                                                       FileChooserParams params) {
                if (upload != null) upload.onReceiveValue(null);
                upload = callback;
                startActivityForResult(params.createIntent(), 11);
                return true;
            }
        });
        browser.setDownloadListener((url, agent, disposition, mime, size) -> {
            if (!trusted(Uri.parse(url))) return;
            String filename = URLUtil.guessFileName(url,disposition,mime).replaceAll("[^a-zA-Z0-9_.-]", "_");
            DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null) req.addRequestHeader("Cookie",cookie);
            req.setDestinationInExternalFilesDir(this,Environment.DIRECTORY_DOWNLOADS,filename);
            req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            ((DownloadManager)getSystemService(DOWNLOAD_SERVICE)).enqueue(req);
            Toast.makeText(this,"Downloading " + filename,Toast.LENGTH_SHORT).show();
        });
        browser.loadUrl(origin + "/");
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request,result,data);
        if (request==11 && upload!=null) {
            upload.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result,data));
            upload=null;
        }
    }

    @Override public void onBackPressed() {
        if(browser!=null && browser.canGoBack()) browser.goBack();
        else finish();
    }
}
