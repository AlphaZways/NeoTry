using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

namespace NeoTryLauncher
{
    /// <summary>
    /// 便携版启动器：调用同目录 runtime\pythonw.exe 运行 main.py。
    /// 不编译主程序，只负责找到内置解释器并启动它。
    /// </summary>
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            string runtime = Path.Combine(dir, "runtime");
            string script = Path.Combine(dir, "main.py");

            // 有命令行参数时用 python.exe（能看到输出），否则用 pythonw.exe（无黑窗）
            string exeName = args.Length > 0 ? "python.exe" : "pythonw.exe";
            string python = Path.Combine(runtime, exeName);

            if (!File.Exists(python) || !File.Exists(script))
            {
                MessageBox.Show(
                    "没有找到内置运行环境，请确认以下内容完整：\n\n  runtime\\" + exeName + "\n  main.py\n\n当前目录：" + dir,
                    "NeoTry 启动失败",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }

            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = python;
            psi.WorkingDirectory = dir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = args.Length > 0;
            psi.Arguments = Quote(script);
            for (int i = 0; i < args.Length; i++)
            {
                psi.Arguments += " " + Quote(args[i]);
            }
            try
            {
                psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                psi.EnvironmentVariables["PYTHONUTF8"] = "1";
            }
            catch (Exception) { }

            try
            {
                Process.Start(psi);
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show("启动失败：" + ex.Message, "NeoTry",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }

        private static string Quote(string s)
        {
            return "\"" + s.Replace("\"", "\\\"") + "\"";
        }
    }
}
