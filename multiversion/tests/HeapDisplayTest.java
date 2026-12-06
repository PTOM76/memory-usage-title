import net.pitan76.memoryusagetitle.MemoryUsageTitle;
public class HeapDisplayTest {
 public static void main(String[] args) {
   long g=1073741824L;
   eq("RAM: 12.00 / 20.00 GiB (60.0%)", MemoryUsageTitle.formatUsage(12*g,20*g));
   eq("RAM: 0.00 / 1.00 GiB (0.0%)", MemoryUsageTitle.formatUsage(0,g));
   eq("RAM: 1.00 / 1.00 GiB (100.0%)", MemoryUsageTitle.formatUsage(g,g));
   eq("Memory: unavailable", MemoryUsageTitle.formatUsage(0,0));
   java.util.Locale.setDefault(java.util.Locale.GERMANY);
   eq("RAM: 0.50 / 1.00 GiB (50.0%)", MemoryUsageTitle.formatUsage(g/2,g));
   if (!MemoryUsageTitle.getUsageString().startsWith("RAM: ")) throw new AssertionError();
   System.out.println("6 heap format/runtime checks passed");
 }
 static void eq(String a,String b){if(!a.equals(b))throw new AssertionError(a+" != "+b);}
}
