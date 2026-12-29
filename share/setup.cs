// The setup program (and, compiled with REMOVE, the one that takes it off again). Per user, no admin rights, nothing downloaded.
// /silent: no window. Built by build.py with the compiler that comes with Windows, so only C# 5.
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.IO; using System.IO.Compression;
using System.Reflection; using System.Runtime.InteropServices; using System.Text; using System.Threading; using System.Windows.Forms; using Microsoft.Win32;
[assembly: AssemblyTitle("ReDrafted")] [assembly: AssemblyProduct("ReDrafted")] [assembly: AssemblyCompany("Mosallamy")]
[assembly: AssemblyVersion(Setup.Version + ".0")] [assembly: AssemblyFileVersion(Setup.Version + ".0")]

/// What went wrong, in English for the file it is written to; Shown is what people see. {0}: a value.
class Stop : Exception { public string Link, Shown; public Stop(string m, string link = null, string value = "") : base(m.Replace("{0}", value)) { Link = link; Shown = Say.T(m, value); } }

/// The Arabic of the texts below, for a Windows that is in Arabic. build.py puts it in from words.py; /ar and /en choose by hand.
static class Say {
    [DllImport("kernel32")] static extern ushort GetUserDefaultUILanguage();
    public static bool Arabic = (GetUserDefaultUILanguage() & 0x3FF) == 1;
    static readonly Dictionary<string, string> Words = new Dictionary<string, string> { /*@WORDS@*/ };
    public static string T(string s, string value = "") { string ar; return (Arabic && Words.TryGetValue(s, out ar) ? ar : s).Replace("{0}", value); }
}

static class Setup {
    static string T(string s, string value = "") { return Say.T(s, value); }
    public const string Version = "@VERSION@"; const string Name = "ReDrafted", Class = "ReDrafted", Before = "Mosallamy Rewrite";    // Before: its name up to version 1.1
    static readonly string Local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static readonly string Dir = Path.Combine(Local, "Programs", Name), Data = Path.Combine(Local, Name);     // the program; the user's key, notes and log
    static readonly string Exe = Path.Combine(Dir, "python", Name + ".exe"), App = Path.Combine(Dir, "app", "app.py"), Remover = Path.Combine(Dir, "Remove " + Name + ".exe");
    static readonly string Link = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), Name + ".lnk");
    const string Run = @"Software\Microsoft\Windows\CurrentVersion\Run", Entry = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\ReDrafted";

    [DllImport("user32", CharSet = CharSet.Unicode)] static extern IntPtr FindWindowW(string c, string t);
    [DllImport("user32")] static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32")] static extern bool AllowSetForegroundWindow(int pid);

    static bool Ours(string path) { return path != null && path.StartsWith(Dir + "\\", StringComparison.OrdinalIgnoreCase); }
    static string PathOf(Process p) { try { return p.MainModule.FileName; } catch { return null; } }
    static List<Process> Running() { var l = new List<Process>(); foreach (var p in Process.GetProcessesByName(Name)) if (Ours(PathOf(p))) l.Add(p); return l; }

    static void CheckPC() {
        if (!Environment.Is64BitOperatingSystem || Environment.OSVersion.Version.Major < 10) throw new Stop("This needs 64-bit Windows 10 or 11.");
        object net = Registry.GetValue(@"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full", "Release", 0);
        if (!(net is int) || (int)net < 461808) throw new Stop("This needs .NET Framework 4.7.2 or later. Run Windows Update, then try again.");
        const string web = @"\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"; string v = null;
        foreach (var root in new[] { @"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Microsoft", @"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft", @"HKEY_CURRENT_USER\Software\Microsoft" })
            v = v ?? Registry.GetValue(root + web, "pv", null) as string;
        if (string.IsNullOrEmpty(v) || v == "0.0.0.0") throw new Stop("Windows is missing Microsoft's WebView2, which draws the popup. Install it from Microsoft, then run this again.", "https://go.microsoft.com/fwlink/p/?LinkId=2124703");
        var h = FindWindowW(Class, null); int pid;
        if (h != IntPtr.Zero) { GetWindowThreadProcessId(h, out pid); if (!Ours(PathOf(Process.GetProcessById(pid)))) throw new Stop("Another copy of ReDrafted is already running on this PC, so this one was not installed. Exit it from its icon by the clock first."); }
    }

    static void Close() {
        var h = FindWindowW(Class, null); if (h != IntPtr.Zero && Running().Count > 0) PostMessageW(h, 0x10, IntPtr.Zero, IntPtr.Zero);
        for (int i = 0; i < 80 && Running().Count > 0; i++) Thread.Sleep(100);
        for (int i = 0; i < 4; i++) { foreach (var p in Running()) try { p.Kill(); p.WaitForExit(3000); } catch { } Thread.Sleep(300); }    // by its own path, nothing else; again, in case it was just starting over
    }

    static object Shortcut() { var t = Type.GetTypeFromProgID("WScript.Shell"); return t.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, Activator.CreateInstance(t), new object[] { Link }); }
    static bool LinkIsOurs() { if (!File.Exists(Link)) return false; var l = Shortcut(); return Ours(l.GetType().InvokeMember("TargetPath", BindingFlags.GetProperty, null, l, null) as string); }

    static void Delete(string dir) {
        for (int i = 0; Directory.Exists(dir); i++) try { Directory.Delete(dir, true); } catch { if (i > 20) throw; Thread.Sleep(250); }
    }

#if !REMOVE
    static bool Update { get { return File.Exists(App); } }
    /// Someone who has it under its old name: take that copy off and keep the key and the notes. Two copies would fight over the shortcut.
    static void TakeOver() {
        string dir = Path.Combine(Local, "Programs", Before), data = Path.Combine(Local, Before), remover = Path.Combine(dir, "Remove " + Before + ".exe");
        if (File.Exists(remover)) {
            Process.Start(new ProcessStartInfo(remover, "/silent /keep") { UseShellExecute = false });
            for (int i = 0; Directory.Exists(dir); i++) { if (i > 160) throw new Stop("The old version, {0}, could not be removed. Remove it in Windows Settings, then run this again. Your key and notes stay.", null, Before); Thread.Sleep(250); }
        }
        if (Directory.Exists(data) && !Directory.Exists(Data)) Directory.Move(data, Data);
    }
    static void Work() {
        CheckPC();
        string fresh = Dir + ".new", old = Dir + ".old"; Delete(fresh); Delete(old); Directory.CreateDirectory(fresh);
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip")) using (var z = new ZipArchive(s)) z.ExtractToDirectory(fresh);
        TakeOver(); Close();
        if (Directory.Exists(Dir)) for (int i = 0; ; i++) try { Directory.Move(Dir, old); break; } catch { if (i > 20) { Delete(fresh); throw new Stop("The old version could not be replaced. Restart the PC, then run this again."); } Thread.Sleep(250); }
        for (int i = 0; ; i++) try { Directory.Move(fresh, Dir); break; } catch { if (i > 20) { if (Directory.Exists(old)) Directory.Move(old, Dir); throw; } Thread.Sleep(250); }    // a virus scanner may still be reading it
        try { Delete(old); } catch { }
        Directory.CreateDirectory(Data); File.Delete(Path.Combine(Data, "STOP"));
        string q = "\"" + App + "\"";
        using (var k = Registry.CurrentUser.CreateSubKey(Run)) k.SetValue(Name, "\"" + Exe + "\" " + q);
        object l = Shortcut();
        Action<string, string> set = (n, v) => l.GetType().InvokeMember(n, BindingFlags.SetProperty, null, l, new object[] { v });
        set("TargetPath", Exe); set("Arguments", q + " --open"); set("WorkingDirectory", Dir); set("IconLocation", Path.Combine(Dir, "app", "ui", "mark.ico")); set("Description", "Rewrite the text you select");
        l.GetType().InvokeMember("Save", BindingFlags.InvokeMethod, null, l, null);
        long size = 0; foreach (var f in new DirectoryInfo(Dir).GetFiles("*", SearchOption.AllDirectories)) size += f.Length;
        using (var k = Registry.CurrentUser.CreateSubKey(Entry)) {
            k.SetValue("DisplayName", Name); k.SetValue("DisplayVersion", Version); k.SetValue("Publisher", "Mosallamy"); k.SetValue("DisplayIcon", Path.Combine(Dir, "app", "ui", "mark.ico")); k.SetValue("InstallLocation", Dir);
            k.SetValue("UninstallString", "\"" + Remover + "\""); k.SetValue("QuietUninstallString", "\"" + Remover + "\" /silent"); k.SetValue("EstimatedSize", (int)(size / 1024)); k.SetValue("NoModify", 1); k.SetValue("NoRepair", 1);
        }
        var app = Process.Start(new ProcessStartInfo(Exe, q) { UseShellExecute = false, WorkingDirectory = Dir });
        AllowSetForegroundWindow(app.Id);
        for (int i = 0; i < 300; i++) { if (FindWindowW(Class, null) != IntPtr.Zero) return; if (app.HasExited && Running().Count == 0) break; Thread.Sleep(100); }
        throw new Stop("It is installed, but it did not start. The reason is in {0}", null, Path.Combine(Data, "rewrite.log"));
    }
    static string Title { get { return Update ? T("Update {0}", Name) : Name; } }
    static string Words { get { return Update ? T("This replaces the version on this PC with {0}. Your key and notes stay as they are.", Version)
        : T("Select text in any program, press Ctrl+Space, and pick what to do with it: make a message to an AI clearer, fix mistakes, rewrite, translate or summarise.\n\nIt works with your own free key from Gemini, Groq or OpenRouter. The next page shows how to get one."); } }
    static string Small { get { return T("Installs for you only. No admin rights needed."); } } static string Verb { get { return Update ? T("Update") : T("Install"); } } static string Doing { get { return T("Installing…"); } } const bool Removes = false;
    static string Done = null;
#else
    static bool keep;
    static void Work() {
        Close();
        using (var k = Registry.CurrentUser.CreateSubKey(Run)) k.DeleteValue(Name, false);
        if (LinkIsOurs()) File.Delete(Link); Delete(Dir); Registry.CurrentUser.DeleteSubKeyTree(Entry, false);
        try { Delete(Path.Combine(Path.GetTempPath(), Class)); } catch { }
        if (!keep) Delete(Data);
    }
    static string Title { get { return T("Remove {0}", Name); } } static string Words { get { return T("This takes ReDrafted off this PC."); } } const string Small = ""; static string Verb { get { return T("Remove"); } } static string Doing { get { return T("Removing…"); } }
    static string Done { get { return T("ReDrafted is removed."); } } const bool Removes = true;
#endif

    [STAThread] static int Main(string[] args) {
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        bool silent = Array.IndexOf(args, "/silent") >= 0;
        if (Array.IndexOf(args, "/ar") >= 0) Say.Arabic = true; if (Array.IndexOf(args, "/en") >= 0) Say.Arabic = false;
#if REMOVE
        keep = Array.IndexOf(args, "/keep") >= 0; string me = Application.ExecutablePath;
        if (Ours(me)) {                                                                          // it cannot delete itself: go on from a copy
            string copy = Path.Combine(Path.GetTempPath(), "Remove " + Name + ".exe"); File.Copy(me, copy, true);
            Process.Start(new ProcessStartInfo(copy, string.Join(" ", args)) { UseShellExecute = false, WorkingDirectory = Path.GetTempPath() }); return 0;      // do not wait: that would keep this file in use
        }
#endif
        if (silent) try { Work(); return 0; } catch (Exception e) {
            File.WriteAllText(Path.Combine(Path.GetTempPath(), "ReDrafted setup.txt"), e.ToString());
            if (Directory.Exists(Data)) try { File.WriteAllText(Path.Combine(Data, "setup.txt"), e.ToString()); } catch { }      // the app reads it here: its temp folder may be another one
#if !REMOVE
            if (Running().Count == 0 && File.Exists(Exe)) Process.Start(new ProcessStartInfo(Exe, "\"" + App + "\"") { UseShellExecute = false, WorkingDirectory = Dir });      // an update that fails leaves the old version, running
#endif
            return 1; }
        Application.Run(new Page()); return 0;
    }

    class Page : Form {
        static readonly Color Ink = Color.FromArgb(0x14, 0x14, 0x14), Ink2 = Color.FromArgb(0x4b, 0x47, 0x41), Ink3 = Color.FromArgb(0x6f, 0x6a, 0x61), Paper = Color.FromArgb(0xf7, 0xf4, 0xf0), Bad = Color.FromArgb(0xa9, 0x3a, 0x14);
        Label words, small; Button go; LinkLabel link; CheckBox also; bool busy, over;
        Label Text_(string t, Font f, Color c, int y, int h) { var l = new Label { Text = t, Font = f, ForeColor = c, Left = 25, Top = y, Width = 404, Height = h, UseMnemonic = false }; Controls.Add(l); return l; }
        public Page() {
            AutoScaleDimensions = new SizeF(96, 96); AutoScaleMode = AutoScaleMode.Dpi; ClientSize = new Size(460, 316); BackColor = Paper; Font = new Font("Segoe UI", 10f);
            FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false; StartPosition = FormStartPosition.CenterScreen; Text = Removes ? Setup.Name : T("{0} setup", Setup.Name);
            if (Say.Arabic) { RightToLeft = RightToLeft.Yes; RightToLeftLayout = true; } Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            Controls.Add(new PictureBox { Image = new Icon(Icon, 48, 48).ToBitmap(), SizeMode = PictureBoxSizeMode.Zoom, Left = 28, Top = 26, Width = 40, Height = 40 });
            var t = Text_(Title + ".", new Font("Segoe UI Semibold", 15f), Ink, 30, 34); t.Left = 79; t.Width = 360;
            words = Text_(Words, Font, Ink2, 86, 132); small = Text_(Small, new Font("Segoe UI", 9f), Ink3, 226, 20);
            go = new Button { Text = Verb, Left = 28, Top = 254, Width = 128, Height = 40, FlatStyle = FlatStyle.Flat, BackColor = Ink, ForeColor = Paper, Font = new Font("Segoe UI Semibold", 10f) }; go.FlatAppearance.BorderSize = 0; go.Click += Go; Controls.Add(go); AcceptButton = go;
            link = new LinkLabel { Text = T("Open Microsoft's download"), Left = 172, Top = 264, Width = 240, Visible = false, LinkColor = Ink, ActiveLinkColor = Ink }; link.LinkClicked += (s, e) => Process.Start((string)link.Tag); Controls.Add(link);
            also = new CheckBox { Text = T("Also delete my key and notes"), Checked = true, Left = 28, Top = 130, Width = 380, Height = 28, ForeColor = Ink, Visible = Removes }; Controls.Add(also); also.BringToFront();
            FormClosing += (s, e) => e.Cancel = busy;
        }
        void Go(object s, EventArgs e) {
            if (over) { Close(); return; }
            busy = true; go.Enabled = also.Enabled = false; go.Text = Doing; small.Text = ""; link.Visible = false;
#if REMOVE
            keep = !also.Checked;
#endif
            var th = new Thread(() => { Exception bad = null; try { Work(); } catch (Exception x) { bad = x; } Invoke((Action)(() => End(bad))); }); th.SetApartmentState(ApartmentState.STA); th.Start();
        }
        void End(Exception bad) {
            busy = false; go.Enabled = also.Enabled = true; go.Text = Verb;
            if (bad != null) { var st = bad as Stop; words.Text = st != null ? st.Shown : T("It did not work: {0}", bad.Message); words.ForeColor = Bad; if (st != null && st.Link != null) { link.Tag = st.Link; link.Visible = true; } go.Text = T("Try again"); return; }
            if (Done == null && !File.Exists(Path.Combine(Data, "gemini.key"))) { Close(); return; }       // the app's own page for the key is open now
            over = true; also.Visible = false; words.Text = Done ?? T("Version {0} is running. Select text and press your shortcut: Ctrl+Space, unless you changed it.", Version); go.Text = T("Close");
        }
    }
}
