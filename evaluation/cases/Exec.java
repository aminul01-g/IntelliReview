public class Exec {
    public void run(String cmd) throws Exception {
        Runtime.getRuntime().exec(cmd);
    }
}
