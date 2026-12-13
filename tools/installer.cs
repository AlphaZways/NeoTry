using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace NeoTrySetup
{
    internal static class Program
    {
        public const string AppName = "NeoTry";
        // 由 tools/build_installer.py 在编译前从 libs/config.py 同步，避免版本号漂移
        public const string Version = "1.7.3.0";
        public const string Payload = "payload.zip";

        [STAThread]
        private static int Main(string[] args)
        {
            bool silent = false;
            bool noLaunch = false;
            string target = null;
            foreach (string raw in args)
            {
                string a = raw.Trim('"');
                if (a.Equals("/S", StringComparison.OrdinalIgnoreCase)) silent = true;
                else if (a.Equals("/NOLAUNCH", StringComparison.OrdinalIgnoreCase)) noLaunch = true;
                else if (a.StartsWith("/D=", StringComparison.OrdinalIgnoreCase))
                    target = a.Substring(3).Trim('"').TrimEnd('\\');
            }
            if (string.IsNullOrEmpty(target))
                target = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), AppName);

            if (silent)
            {
                try
                {
                    Installer.Install(target, true, false, null, noLaunch);
                    return 0;
                }
                catch (Exception ex)
                {
                    try { Console.Error.WriteLine("安装失败：" + ex.Message); } catch (Exception) { }
                    return 1;
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm(target));
            return 0;
        }
    }

    internal static class Installer
    {
        public static int Count()
        {
            using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream(Program.Payload))
            using (ZipArchive zip = new ZipArchive(s, ZipArchiveMode.Read))
                return zip.Entries.Count;
        }

        /// <summary>
        /// 兼容旧版 .NET 的路径处理：不使用 \\?\ 前缀（4.x 的 Path 归一化会报非法字符），
        /// 超长路径由下方 PathTooLongException 分支给出明确提示。
        /// </summary>
        private static string LP(string path)
        {
            return path;
        }

        public static void Install(string target, bool desktopShortcut, bool startMenu,
                                   Action<int, int, string> progress, bool launch)
        {
            target = Path.GetFullPath(target).TrimEnd(Path.DirectorySeparatorChar);
            if (target.Length > 130)
                throw new PathTooLongException(
                    "安装路径过长（Windows 限制 260 字符）。请选择更短的目录，例如默认的本地应用数据目录。");
            List<string> warnings = new List<string>();
            Directory.CreateDirectory(LP(target));

            Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream(Program.Payload);
            if (payload == null)
                throw new InvalidOperationException("安装包数据损坏：找不到内嵌的 payload.zip，请重新下载。");

            int done = 0;
            using (payload)
            using (ZipArchive zip = new ZipArchive(payload, ZipArchiveMode.Read))
            {
                int total = zip.Entries.Count;
                if (total == 0)
                    throw new InvalidDataException("安装包内容为空，请重新下载。");
                foreach (ZipArchiveEntry entry in zip.Entries)
                {
                    string rel = entry.FullName.Replace('/', Path.DirectorySeparatorChar).TrimStart('\\');
                    if (rel.Length == 0) continue;
                    string dest = Path.Combine(target, rel);
                    bool isDir = entry.FullName.EndsWith("/") || entry.FullName.EndsWith("\\");
                    if (isDir)
                    {
                        Directory.CreateDirectory(LP(dest));
                    }
                    else
                    {
                        string dir = Path.GetDirectoryName(dest);
                        if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(LP(dir));
                        entry.ExtractToFile(LP(dest), true);
                    }
                    done++;
                    if (progress != null) progress(done, total, rel);
                }
            }

            WriteUninstaller(target);
            string exe = Path.Combine(target, "NeoTry.exe");
            if (!File.Exists(LP(exe)))
                throw new FileNotFoundException("安装不完整：缺少 NeoTry.exe，请检查磁盘空间后重试。");

            // 快捷方式 / 卸载项属于“锦上添花”，失败不能导致整个安装失败
            if (startMenu)
            {
                try { Shortcuts.Create(ShortcutPath(false), exe, target); }
                catch (Exception e) { warnings.Add("开始菜单快捷方式失败：" + e.Message); }
            }
            if (desktopShortcut)
            {
                try { Shortcuts.Create(ShortcutPath(true), exe, target); }
                catch (Exception e) { warnings.Add("桌面快捷方式失败：" + e.Message); }
            }
            try { Registry.Uninstall(target, exe); }
            catch (Exception e) { warnings.Add("写入卸载信息失败：" + e.Message); }

            WriteLog(target, warnings, done);
            if (launch) Launch(exe, target);
        }

        private static void WriteLog(string target, List<string> warnings, int files)
        {
            try
            {
                StringBuilder sb = new StringBuilder();
                sb.AppendLine("NeoTry 安装日志");
                sb.AppendLine("版本: " + Program.Version);
                sb.AppendLine("目标: " + target);
                sb.AppendLine("时间: " + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
                sb.AppendLine("文件数: " + files);
                foreach (string w in warnings) sb.AppendLine("警告: " + w);
                sb.AppendLine(warnings.Count == 0 ? "结果: 成功" : "结果: 成功（有警告）");
                File.WriteAllText(LP(Path.Combine(target, "install.log")), sb.ToString(),
                                  new UTF8Encoding(false));
            }
            catch (Exception) { }
        }

        public static void Launch(string exe, string dir)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(exe);
                psi.WorkingDirectory = dir;
                psi.UseShellExecute = true;
                Process.Start(psi);
            }
            catch (Exception) { }
        }

        public static string ShortcutPath(bool desktop)
        {
            if (desktop)
            {
                string desk = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                return Path.Combine(desk, Program.AppName + ".lnk");
            }
            string menu = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
            return Path.Combine(menu, Program.AppName + ".lnk");
        }

        private static void WriteUninstaller(string target)
        {
            string bat =
                "@echo off\r\n" +
                "chcp 65001 >nul\r\n" +
                "cd /d \"%~dp0\"\r\n" +
                "taskkill /IM NeoTry.exe /F >nul 2>nul\r\n" +
                "reg delete \"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\NeoTry\" /f >nul 2>nul\r\n" +
                "del /f /q \"%USERPROFILE%\\Desktop\\NeoTry.lnk\" >nul 2>nul\r\n" +
                "del /f /q \"%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\NeoTry.lnk\" >nul 2>nul\r\n" +
                "cd /d \"%TEMP%\"\r\n" +
                "rd /s /q \"%~dp0\"\r\n";
            File.WriteAllText(LP(Path.Combine(target, "卸载 NeoTry.bat")), bat,
                              new System.Text.UTF8Encoding(false));
        }
    }

    internal static class Shortcuts
    {
        public static void Create(string linkPath, string exe, string workdir)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null)
                throw new InvalidOperationException("系统未注册 WScript.Shell，无法创建快捷方式");
            // 用 dynamic 走 IDispatch：对 __ComObject 用反射 SetProperty 会抛“调用的目标发生了异常”
            dynamic shell = Activator.CreateInstance(shellType);
            dynamic shortcut = shell.CreateShortcut(linkPath);
            shortcut.TargetPath = exe;
            shortcut.WorkingDirectory = workdir;
            shortcut.IconLocation = exe + ",0";
            shortcut.Description = "NeoTry 文件管理器";
            shortcut.Save();
        }
    }

    internal static class Registry
    {
        public static void Uninstall(string target, string exe)
        {
            try
            {
                using (RegistryKey k = Microsoft.Win32.Registry.CurrentUser.CreateSubKey(
                    @"Software\Microsoft\Windows\CurrentVersion\Uninstall\NeoTry"))
                {
                    if (k == null) return;
                    k.SetValue("DisplayName", "NeoTry 文件管理器");
                    k.SetValue("DisplayVersion", Program.Version);
                    k.SetValue("Publisher", "NeoTry");
                    k.SetValue("InstallLocation", target);
                    k.SetValue("DisplayIcon", exe);
                    k.SetValue("UninstallString", "\"" + Path.Combine(target, "卸载 NeoTry.bat") + "\"");
                    k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                    k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                }
            }
            catch (Exception) { }
        }
    }

    internal class SetupForm : Form
    {
        private readonly TextBox _path;
        private readonly CheckBox _desktop;
        private readonly CheckBox _launch;
        private readonly Button _install;
        private readonly Button _cancel;
        private readonly ProgressBar _bar;
        private readonly Label _status;
        private bool _busy;

        public SetupForm(string target)
        {
            Text = "NeoTry 安装程序";
            ClientSize = new Size(560, 300);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            try
            {
                Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch (Exception) { }

            Label title = new Label();
            title.Text = "安装 NeoTry " + Program.Version;
            title.Font = new Font("Microsoft YaHei UI", 15F, FontStyle.Bold);
            title.AutoSize = true;
            title.Location = new Point(24, 20);
            Controls.Add(title);

            Label sub = new Label();
            sub.Text = "内置 Python 运行环境，安装后无需再装任何依赖。";
            sub.AutoSize = true;
            sub.ForeColor = Color.DimGray;
            sub.Location = new Point(27, 56);
            Controls.Add(sub);

            Label where = new Label();
            where.Text = "安装位置";
            where.AutoSize = true;
            where.Location = new Point(27, 96);
            Controls.Add(where);

            _path = new TextBox();
            _path.Text = target;
            _path.Location = new Point(27, 116);
            _path.Width = 420;
            Controls.Add(_path);

            Button browse = new Button();
            browse.Text = "浏览…";
            browse.Location = new Point(455, 114);
            browse.Width = 80;
            browse.Click += delegate
            {
                using (FolderBrowserDialog dlg = new FolderBrowserDialog())
                {
                    dlg.Description = "选择 NeoTry 安装目录";
                    if (dlg.ShowDialog(this) == DialogResult.OK) _path.Text = dlg.SelectedPath;
                }
            };
            Controls.Add(browse);

            _desktop = new CheckBox();
            _desktop.Text = "创建桌面快捷方式";
            _desktop.Checked = true;
            _desktop.AutoSize = true;
            _desktop.Location = new Point(27, 150);
            Controls.Add(_desktop);

            _launch = new CheckBox();
            _launch.Text = "安装完成后启动 NeoTry";
            _launch.Checked = true;
            _launch.AutoSize = true;
            _launch.Location = new Point(210, 150);
            Controls.Add(_launch);

            _bar = new ProgressBar();
            _bar.Location = new Point(27, 184);
            _bar.Width = 508;
            _bar.Height = 18;
            Controls.Add(_bar);

            _status = new Label();
            _status.Text = "准备就绪";
            _status.AutoSize = false;
            _status.Width = 508;
            _status.Location = new Point(27, 208);
            _status.ForeColor = Color.DimGray;
            Controls.Add(_status);

            _install = new Button();
            _install.Text = "安装";
            _install.Location = new Point(360, 248);
            _install.Width = 84;
            _install.Height = 30;
            _install.Click += delegate { StartInstall(); };
            Controls.Add(_install);

            _cancel = new Button();
            _cancel.Text = "取消";
            _cancel.Location = new Point(452, 248);
            _cancel.Width = 84;
            _cancel.Height = 30;
            _cancel.Click += delegate { Close(); };
            Controls.Add(_cancel);

            AcceptButton = _install;
            CancelButton = _cancel;
        }

        private void StartInstall()
        {
            if (_busy) return;
            string target = _path.Text.Trim();
            if (string.IsNullOrEmpty(target))
            {
                MessageBox.Show(this, "请填写安装目录", "NeoTry", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            _busy = true;
            _install.Enabled = false;
            _cancel.Enabled = false;
            _path.Enabled = false;
            _status.Text = "正在解压…";

            bool desktop = _desktop.Checked;
            bool launch = _launch.Checked;
            Thread t = new Thread(delegate ()
            {
                try
                {
                    Installer.Install(target, desktop, true, delegate (int done, int total, string name)
                    {
                        if (IsDisposed) return;
                        BeginInvoke(new Action(delegate
                        {
                            if (total > 0) _bar.Value = (int)(done * 100L / total);
                            _status.Text = "正在安装（" + done + "/" + total + "）" + name;
                        }));
                    }, false);

                    BeginInvoke(new Action(delegate
                    {
                        _bar.Value = 100;
                        _status.Text = "安装完成：" + target;
                        _busy = false;
                        _cancel.Text = "完成";
                        _cancel.Enabled = true;
                        _cancel.Click += delegate { Close(); };
                        if (launch) Installer.Launch(Path.Combine(target, "NeoTry.exe"), target);
                    }));
                }
                catch (Exception ex)
                {
                    string msg;
                    if (ex is UnauthorizedAccessException)
                        msg = "没有写入权限。\n\n请换一个目录（推荐默认的「本地应用数据」），"
                            + "或右键安装程序选择「以管理员身份运行」。\n\n" + ex.Message;
                    else if (ex is PathTooLongException)
                        msg = "安装路径太长。\n\n请选择更短的目标目录后重试。\n\n" + ex.Message;
                    else if (ex is IOException)
                        msg = "目标文件被占用。\n\n请先关闭正在运行的 NeoTry，"
                            + "再点一次「安装」。\n\n" + ex.Message;
                    else
                        msg = "安装失败：" + ex.Message;
                    msg += "\n\n详细日志：目标目录下的 install.log";
                    BeginInvoke(new Action(delegate
                    {
                        _busy = false;
                        _install.Enabled = true;
                        _cancel.Enabled = true;
                        _path.Enabled = true;
                        MessageBox.Show(this, msg, "NeoTry",
                                        MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }));
                }
            });
            t.IsBackground = true;
            t.Start();
        }
    }
}
