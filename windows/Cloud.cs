using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

class Nexora : Form {
    const string Site = "https://nexora-ai-prashant.onrender.com";
    private WebView2 web;

    [STAThread]
    static void Main() {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Nexora());
    }

    public Nexora() {
        Text = "Nexora AI";
        Width = 1280;
        Height = 850;
        StartPosition = FormStartPosition.CenterScreen;
        Shown += async (sender, args) => {
            try {
                string profile = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData),"NexoraAI","CloudProfile");
                var environment = await CoreWebView2Environment.CreateAsync(null,profile);
                web = new WebView2 { Dock = DockStyle.Fill };
                Controls.Add(web);
                await web.EnsureCoreWebView2Async(environment);
                var core = web.CoreWebView2;
                core.Settings.AreHostObjectsAllowed = false;
                core.Settings.IsWebMessageEnabled = false;
                core.NavigationStarting += (s,e) => {
                    if (!Allowed(e.Uri)) e.Cancel = true;
                };
                core.NewWindowRequested += (s,e) => {
                    e.Handled = true;
                    if (Allowed(e.Uri)) core.Navigate(e.Uri);
                };
                core.Navigate(Site + "/");
            } catch (Exception) {
                Process.Start(new ProcessStartInfo(Site) { UseShellExecute = true });
                Close();
            }
        };
        KeyPreview = true;
        KeyDown += (sender,e) => {
            if (web == null || web.CoreWebView2 == null) return;
            if (e.Alt && e.KeyCode == Keys.Left && web.CanGoBack) web.GoBack();
            if (e.KeyCode == Keys.F5) web.Reload();
        };
    }

    private static bool Allowed(string address) {
        Uri uri;
        return Uri.TryCreate(address,UriKind.Absolute,out uri)
            && uri.GetLeftPart(UriPartial.Authority)==Site;
    }
}
