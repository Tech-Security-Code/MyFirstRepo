using System;
using System.Diagnostics;
using System.IO;

class Launcher {
    static int Main() {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        var info = new ProcessStartInfo(Path.Combine(root, "runtime", "python.exe"), "-m scripts.launch");
        info.WorkingDirectory = root;
        info.UseShellExecute = false;
        using (var app = Process.Start(info)) {
            app.WaitForExit();
            if (app.ExitCode != 0) {
                Console.WriteLine("Startup failed. Press Enter to close.");
                Console.ReadLine();
            }
            return app.ExitCode;
        }
    }
}
