import javax.tools.*;
import com.sun.source.util.JavacTask;
import java.util.*;
import java.io.*;
/** Parse only: checks Java grammar, not Android API symbols. */
public class ParseJava {
 public static void main(String[] args) throws Exception {
   JavaCompiler c=ToolProvider.getSystemJavaCompiler();
   if(c==null)throw new IllegalStateException("compiler module unavailable");
   DiagnosticCollector<JavaFileObject> d=new DiagnosticCollector<>();
   try(StandardJavaFileManager f=c.getStandardFileManager(d,null,java.nio.charset.StandardCharsets.UTF_8)){
     JavacTask task=(JavacTask)c.getTask(null,f,d,Arrays.asList("-proc:none","-source","8"),null,f.getJavaFileObjectsFromStrings(Arrays.asList(args)));
     int count=0;for(Object unit:task.parse())count++;
     for(Diagnostic<?> x:d.getDiagnostics())if(x.getKind()==Diagnostic.Kind.ERROR)throw new IllegalStateException(x.toString());
     System.out.println("PASS Java 8 source grammar: "+count+" files; Android API typecheck not performed");
   }
 }
}
