import com.sun.jdi.*;
import com.sun.jdi.event.*;
import com.sun.jdi.request.*;
import java.io.*;
import java.util.*;
public class BoardJDI {
 static String encode(String s){return Base64.getEncoder().encodeToString(s.getBytes(java.nio.charset.StandardCharsets.UTF_8));}
 public static void main(String[] args)throws Exception{
  var connector=Bootstrap.virtualMachineManager().defaultConnector();
  var a=connector.defaultArguments();
  a.get("main").setValue("Main");
  a.get("options").setValue("-cp . -Dfile.encoding=UTF-8");
  var vm=connector.launch(a);
  try{
   var proc=vm.process();
   for(var src:List.of(proc.getInputStream(),proc.getErrorStream())){
    new Thread(()->{try(var o=new FileOutputStream("result",true)){src.transferTo(o);}catch(Exception ignored){}}).start();
   }
   new Thread(()->{try(var o=proc.getOutputStream()){java.nio.file.Files.copy(java.nio.file.Path.of("input"),o);}catch(Exception ignored){}}).start();
   var mgr=vm.eventRequestManager();
   var prep=mgr.createClassPrepareRequest();prep.addClassFilter("Main*");prep.enable();
   var reader=new BufferedReader(new InputStreamReader(System.in));
   String command=reader.readLine();
   var breaks=new ArrayList<BreakpointRequest>();
   while(true){
    var events=vm.eventQueue().remove();
    for(var e:events){
     if(e instanceof VMDeathEvent || e instanceof VMDisconnectEvent){proc.waitFor();return;}
     if(e instanceof ClassPrepareEvent cp){
      for(var l:cp.referenceType().allLineLocations()){
       var b=mgr.createBreakpointRequest(l);breaks.add(b);
       if(command.equals("*")||command.contains(","+l.lineNumber()+","))b.enable();
      }
     }
     if(e instanceof BreakpointEvent bp){
      var f=bp.thread().frame(0);
      System.out.println("L "+bp.location().lineNumber()+" "+bp.location().method().name());
      for(var v:f.visibleVariables())System.out.println("V "+v.name()+" "+encode(String.valueOf(f.getValue(v))));
      System.out.println("READY");System.out.flush();
      command=reader.readLine();if(command==null)return;
      for(var b:breaks)b.setEnabled(command.equals("*")||command.contains(","+b.location().lineNumber()+","));
     }
    }
    events.resume();
   }
  }finally{try{vm.exit(0);}catch(Exception ignored){}}
 }
}
