using System;
using System.Diagnostics;
using System.IO;
using System.Threading;

class Launcher {
    static int Main() {
        using (var guard = new Mutex(false, @"Local\NexoraAI.Desktop")) {
            if (!guard.WaitOne(0)) {
                Process.Start("http://127.0.0.1:8000");
                return 0;
            }
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string data = Path.Combine(Environment.GetFolderPath(
                Environment.SpecialFolder.LocalApplicationData), "NexoraAI", "data");
            Directory.CreateDirectory(data);
            var info = new ProcessStartInfo(Path.Combine(root, "runtime", "python.exe"),
                                            "-m scripts.launch");
            info.WorkingDirectory = root;
            info.UseShellExecute = false;
            info.EnvironmentVariables["NEXORA_DATA"] = data;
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
}
