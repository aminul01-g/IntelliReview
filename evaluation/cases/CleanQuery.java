public class CleanQuery {
    public void find(java.sql.Connection c, String name) throws Exception {
        var ps = c.prepareStatement("SELECT * FROM users WHERE name = ?");
        ps.setString(1, name);
        ps.executeQuery();
    }
}
