using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
class Launcher {
 [STAThread] static void Main(){
 string d=AppDomain.CurrentDomain.BaseDirectory;
 try{Process.Start(new ProcessStartInfo(Path.Combine(d,@"runtime\pythonw.exe"),"desktop.py"){WorkingDirectory=d,UseShellExecute=false,CreateNoWindow=true});}
 catch(Exception e){MessageBox.Show(e.Message);}
 }}
