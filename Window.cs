using System;
using System.IO;
using System.Windows.Forms;
using System.Drawing;
using System.Runtime.InteropServices;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;
class PulseWindow:Form {
 [DllImport("user32.dll")] static extern bool ReleaseCapture();
 [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h,int m,IntPtr w,IntPtr l);
 [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
 [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h,int attr,ref int value,int size);
 WebView2 view=new WebView2(); string url;
 [STAThread] static void Main(string[] args){SetProcessDPIAware();Application.EnableVisualStyles();Application.Run(new PulseWindow(args[0]));}
 PulseWindow(string link){url=link;Text="Pulse 4";Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);FormBorderStyle=FormBorderStyle.None;BackColor=Color.FromArgb(248,249,253);StartPosition=FormStartPosition.CenterScreen;var wa=Screen.FromPoint(Cursor.Position).WorkingArea;MinimumSize=new Size(740,550);Size=new Size(Math.Min(1370,wa.Width-40),Math.Min(900,wa.Height-44));Padding=new Padding(4);view.Dock=DockStyle.Fill;Controls.Add(view);Shown+=LoadPage;}
 protected override void WndProc(ref Message m){base.WndProc(ref m);if(m.Msg==132 && WindowState==FormWindowState.Normal){Point p=PointToClient(Cursor.Position);int x=p.X<5?1:p.X>=Width-5?2:0;int y=p.Y<5?12:p.Y>=Height-5?15:0;if(x+y!=0)m.Result=(IntPtr)(y==0?9+x:y+x);}}
 void Maximize(){MaximizedBounds=Screen.FromControl(this).WorkingArea;WindowState=WindowState==FormWindowState.Maximized?FormWindowState.Normal:FormWindowState.Maximized;}
 async void LoadPage(object sender,EventArgs e){try{try{int corner=2;DwmSetWindowAttribute(Handle,33,ref corner,4);}catch{}var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PulseCodex","WebView"));await view.EnsureCoreWebView2Async(env);var core=view.CoreWebView2;core.Settings.AreDefaultContextMenusEnabled=false;core.Settings.IsStatusBarEnabled=false;core.NavigationStarting+=(s,a)=>{if(a.Uri!=url)a.Cancel=true;};core.WebMessageReceived+=(s,a)=>{if(a.Source!=url)return;string cmd=a.TryGetWebMessageAsString();switch(cmd){case "close":BeginInvoke(new Action(Close));break;case "min":WindowState=FormWindowState.Minimized;break;case "max":Maximize();break;case "drag":if(WindowState==FormWindowState.Normal){ReleaseCapture();SendMessage(Handle,161,(IntPtr)2,IntPtr.Zero);}break;case "dark":BackColor=Color.FromArgb(16,17,30);break;case "light":BackColor=Color.FromArgb(248,249,253);break;case "ready":Text="Pulse 4 · Codex 消费监控";break;}};core.Navigate(url);}catch(Exception){System.Diagnostics.Process.Start(url);Environment.Exit(2);}}
}
