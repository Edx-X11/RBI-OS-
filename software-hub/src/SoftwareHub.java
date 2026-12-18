import javax.swing.*;
import javax.swing.border.*;
import javax.swing.table.*;
import java.awt.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.List;
import java.util.regex.*;

/** Rose-themed frontend for the package managers shipped by RBI OS. */
public final class SoftwareHub extends JFrame {
    private static final Color BG=new Color(22,12,18), PANEL=new Color(36,19,27), RAISED=new Color(51,26,38),
        BORDER=new Color(74,39,53), TEXT=new Color(241,223,227), MUTED=new Color(158,140,153),
        ROSE=new Color(196,107,120), PINK=new Color(231,163,173);
    private enum Source {
        SYSTEM("System · Arch / CachyOS / RBI"), AUR("AUR · Shelly"), FLATPAK("Flatpak · Flathub"), SNAP("Snap");
        final String label; Source(String value){label=value;} public String toString(){return label;}
    }
    private record App(String name,String version,String description,String id,boolean installed,String repository){}
    private final JComboBox<Source> source=new JComboBox<>(Source.values());
    private final JTextField query=new JTextField();
    private final DefaultTableModel model=new DefaultTableModel(new String[]{"Application","Version","Details","Source","Installed"},0){public boolean isCellEditable(int r,int c){return false;}};
    private final JTable table=new JTable(model);
    private final JTextArea log=new JTextArea(6,50);
    private final JLabel status=new JLabel("  Search the repositories to get started.");
    private final JButton install=button("Install",true), remove=button("Remove",false);
    private List<App> results=new ArrayList<>();

    private SoftwareHub(){
        super("RBI OS · Software Hub"); setDefaultCloseOperation(DISPOSE_ON_CLOSE); setMinimumSize(new Dimension(840,600)); setSize(1040,700);
        getContentPane().setBackground(BG); setLayout(new BorderLayout()); add(header(),BorderLayout.NORTH); add(content(),BorderLayout.CENTER); add(footer(),BorderLayout.SOUTH); setLocationRelativeTo(null); selectionChanged();
    }
    private JPanel header(){
        JPanel p=panel(new BorderLayout(24,0)); p.setBorder(new EmptyBorder(18,24,16,24));
        JPanel title=new JPanel(); title.setOpaque(false); title.setLayout(new BoxLayout(title,BoxLayout.Y_AXIS));
        title.add(label("RBI OS",13,PINK,true)); title.add(Box.createVerticalStrut(3)); title.add(label("Software Hub",26,TEXT,true)); title.add(Box.createVerticalStrut(3)); title.add(label("Find your next favourite app.",13,MUTED,false));
        JPanel search=new JPanel(new BorderLayout(8,8)); search.setOpaque(false); source.setForeground(TEXT); source.setBackground(RAISED); source.setFont(new Font("SansSerif",0,13));
        styleField(query); query.setToolTipText("Search by application or package name"); JButton go=button("Search",true); go.addActionListener(e->search()); query.addActionListener(e->search());
        search.add(source,BorderLayout.WEST); search.add(query,BorderLayout.CENTER); search.add(go,BorderLayout.EAST); p.add(title,BorderLayout.WEST); p.add(search,BorderLayout.CENTER); return p;
    }
    private JComponent content(){
        JPanel shell=panel(new BorderLayout(0,10)); shell.setBorder(new EmptyBorder(0,24,16,24));
        JPanel bar=panel(new BorderLayout()); bar.add(label("  SOURCES     Arch · CachyOS · RBI · AUR · Flathub · Snap",12,MUTED,true),BorderLayout.WEST);
        JButton updates=button("Check for updates",false); updates.addActionListener(e->update()); bar.add(updates,BorderLayout.EAST);
        table.setRowHeight(38); table.setShowGrid(false); table.setFillsViewportHeight(true); table.setBackground(PANEL); table.setForeground(TEXT); table.setSelectionBackground(ROSE); table.setSelectionForeground(BG); table.setFont(new Font("SansSerif",0,13));
        JTableHeader th=table.getTableHeader(); th.setReorderingAllowed(false); th.setBackground(RAISED); th.setForeground(PINK); th.setFont(new Font("SansSerif",1,12));
        table.getColumnModel().getColumn(0).setPreferredWidth(190); table.getColumnModel().getColumn(1).setPreferredWidth(110); table.getColumnModel().getColumn(2).setPreferredWidth(500);
        JScrollPane list=new JScrollPane(table); list.setBorder(new LineBorder(BORDER)); list.getViewport().setBackground(PANEL);
        log.setEditable(false); log.setLineWrap(true); log.setWrapStyleWord(true); log.setFont(new Font(Font.MONOSPACED,0,12)); log.setForeground(MUTED); log.setBackground(PANEL); log.setBorder(new EmptyBorder(9,11,9,11));
        JScrollPane activity=new JScrollPane(log); activity.setBorder(BorderFactory.createTitledBorder(new LineBorder(BORDER),"Activity",0,0,new Font("SansSerif",1,12),PINK));
        JPanel actions=panel(new FlowLayout(FlowLayout.RIGHT,8,4)); install.addActionListener(e->packageAction(false)); remove.addActionListener(e->packageAction(true)); actions.add(remove); actions.add(install);
        JPanel lower=panel(new BorderLayout()); lower.add(activity,BorderLayout.CENTER); lower.add(actions,BorderLayout.SOUTH);
        JSplitPane split=new JSplitPane(JSplitPane.VERTICAL_SPLIT,list,lower); split.setResizeWeight(.68); split.setDividerSize(7); split.setBorder(null); split.setBackground(BG);
        table.getSelectionModel().addListSelectionListener(e->selectionChanged()); shell.add(bar,BorderLayout.NORTH); shell.add(split,BorderLayout.CENTER); return shell;
    }
    private JPanel footer(){JPanel p=panel(new BorderLayout());p.setBorder(new MatteBorder(1,0,0,0,BORDER));status.setForeground(MUTED);status.setFont(new Font("SansSerif",0,12));status.setBorder(new EmptyBorder(8,16,8,8));p.add(status,BorderLayout.CENTER);p.add(label("E_DX ROSE   ",11,PINK,true),BorderLayout.EAST);return p;}

    private void search(){
        String q=query.getText().trim(); if(q.isEmpty()){setStatus("Type an application or package name to search.");return;}
        Source s=(Source)source.getSelectedItem(); boolean addFlathub=false;
        if(s==Source.FLATPAK){try{addFlathub=command(List.of("flatpak","remotes","--columns=name")).stream().noneMatch(x->x.trim().equalsIgnoreCase("flathub"));}
            catch(Exception ex){error("Flatpak unavailable",rootMessage(ex));return;}
            if(addFlathub&&JOptionPane.showConfirmDialog(this,"Flathub is not configured. Add it for your user so the Hub can search and install apps?","Set up Flathub",JOptionPane.OK_CANCEL_OPTION)!=JOptionPane.OK_OPTION)return;}
        final boolean configure=addFlathub; busy(true,"Searching "+s.label+" for “"+q+"”…");
        new SwingWorker<List<App>,Void>(){protected List<App> doInBackground()throws Exception{if(configure)command(List.of("flatpak","remote-add","--user","--if-not-exists","flathub","https://dl.flathub.org/repo/flathub.flatpakrepo"));return find(s,q);}
            protected void done(){try{results=get();model.setRowCount(0);for(App a:results)model.addRow(new Object[]{a.name,a.version,a.description,a.repository,a.installed?"Yes":""});setStatus(results.size()+" result(s) from "+s.label+".");}
                catch(Exception ex){error("Search failed",rootMessage(ex));}finally{busy(false,null);}}}.execute();
    }
    private List<App> find(Source s,String q)throws Exception{return switch(s){case SYSTEM->findSystem(q);case AUR->findAur(q);case FLATPAK->findFlatpak(q);case SNAP->findSnap(q);};}
    private List<App> findSystem(String q)throws Exception{
        List<String> lines=command(List.of("pacman","-Ss",q));List<App> found=new ArrayList<>();Pattern p=Pattern.compile("^([^/\\s]+)/([^\\s]+)\\s+([^\\s]+)(?:\\s+\\[installed(?:[^]]*)])?.*$");
        for(int i=0;i<lines.size();i++){Matcher m=p.matcher(lines.get(i));if(m.matches())found.add(new App(m.group(2),m.group(3),i+1<lines.size()?lines.get(i+1).trim():"",m.group(2),lines.get(i).contains("[installed"),m.group(1)));}return found;
    }
    private List<App> findAur(String q)throws Exception{
        if(!has("shelly"))throw new IOException("Shelly is not installed; the AUR source needs the Shelly CLI.");
        String json=String.join("\n",command(List.of("shelly","--json","search","aur",q)));Matcher objects=Pattern.compile("\\{[^{}]*\\}").matcher(json);List<App> found=new ArrayList<>();
        while(objects.find()){String o=objects.group(),name=jsonField(o,"Name");if(name==null||name.isBlank())continue;String ver=jsonField(o,"Version"),desc=jsonField(o,"Description");boolean installed=false;
            try{installed=!command(List.of("pacman","-Qm",name)).isEmpty();}catch(Exception ignored){}found.add(new App(name,ver==null?"":ver,desc==null?"":desc,name,installed,"AUR"));}return found;
    }
    private List<App> findFlatpak(String q)throws Exception{
        List<String> lines=command(List.of("flatpak","search","--columns=application,name,description,remotes",q));List<App> found=new ArrayList<>();
        for(String line:lines){String[] c=line.split("\\t",4);if(c.length<2||c[0].equalsIgnoreCase("application"))continue;String id=c[0].trim();if(id.isEmpty()||!id.contains("."))continue;
            found.add(new App(c[1].trim(),c.length>3?c[3].trim():"Flathub",c.length>2?c[2].trim():"",id,installed("flatpak",List.of("list","--app","--columns=application"),id),c.length>3?c[3].trim():"Flathub"));}return found;
    }
    private List<App> findSnap(String q)throws Exception{
        List<App> found=new ArrayList<>();for(String line:command(List.of("snap","find",q))){String t=line.trim();if(t.isEmpty()||t.startsWith("Name ")||t.startsWith("No snaps"))continue;String[] c=t.split("\\s{2,}");if(c.length>1&&!c[0].equalsIgnoreCase("name"))found.add(new App(c[0],c[1],c.length>2?c[2]:"",c[0],installed("snap",List.of("list"),c[0]),"Snap Store"));}return found;
    }
    private boolean installed(String exe,List<String> args,String id){try{List<String> c=new ArrayList<>();c.add(exe);c.addAll(args);return command(c).stream().anyMatch(x->x.trim().equals(id)||x.trim().startsWith(id+" "));}catch(Exception ignored){return false;}}

    private void packageAction(boolean uninstall){int row=table.getSelectedRow();if(row<0||row>=results.size())return;App a=results.get(table.convertRowIndexToModel(row));Source s=(Source)source.getSelectedItem();String verb=uninstall?"Remove":"Install";
        String preview=switch(s){case SYSTEM->"pkexec pacman "+(uninstall?"-Rns ":"-S --needed ")+a.id;case AUR->"konsole --separate --hold -e shelly "+(uninstall?"remove aur ":"install aur ")+a.id;case FLATPAK->"flatpak "+(uninstall?"uninstall --user ":"install --user flathub ")+a.id;case SNAP->"pkexec snap "+(uninstall?"remove ":"install ")+a.id;};
        if(JOptionPane.showConfirmDialog(this,verb+" “"+a.name+"” from "+s.label+" · "+a.repository+"?\n\nPackage: "+a.id+"\nCommand: "+preview+"\n\nReview the package manager prompts before confirming.",verb+" application",JOptionPane.OK_CANCEL_OPTION)!=JOptionPane.OK_OPTION)return;
        busy(true,verb+"ing "+a.name+"…");log.setText("$ "+preview+"\n");
        new SwingWorker<List<String>,Void>(){protected List<String> doInBackground()throws Exception{return operate(s,a,uninstall);}protected void done(){try{log.append(String.join("\n",get())+"\nCompleted.\n");setStatus(a.name+" operation completed.");search();}catch(Exception ex){log.append(rootMessage(ex)+"\n");setStatus("Operation failed; see Activity.");}finally{busy(false,null);}}}.execute();
    }
    private List<String> operate(Source s,App a,boolean remove)throws Exception{return switch(s){
        case SYSTEM->command(remove?List.of("pkexec","pacman","-Rns","--noconfirm",a.id):List.of("pkexec","pacman","-S","--needed","--noconfirm",a.id));
        case AUR->{new ProcessBuilder("konsole","--separate","--hold","-e","shelly",remove?"remove":"install","aur",a.id).start();yield List.of("Opened Shelly in a terminal so you can review the AUR transaction.");}
        case FLATPAK->command(remove?List.of("flatpak","uninstall","--user","--noninteractive",a.id):List.of("flatpak","install","--user","--noninteractive","flathub",a.id));
        case SNAP->command(remove?List.of("pkexec","snap","remove",a.id):List.of("pkexec","snap","install",a.id));};}
    private void update(){Source s=(Source)source.getSelectedItem();String preview=switch(s){case SYSTEM->"pkexec pacman -Syu";case AUR->"konsole --separate --hold -e shelly upgrade aur";case FLATPAK->"flatpak update --user";case SNAP->"pkexec snap refresh";};
        if(JOptionPane.showConfirmDialog(this,"Check and install updates from "+s.label+"?\n\n"+preview,"Update applications",JOptionPane.OK_CANCEL_OPTION)!=JOptionPane.OK_OPTION)return;
        busy(true,"Updating "+s.label+"…");log.setText("$ "+preview+"\n");new SwingWorker<List<String>,Void>(){protected List<String> doInBackground()throws Exception{return switch(s){case SYSTEM->command(List.of("pkexec","pacman","-Syu","--noconfirm"));case AUR->{new ProcessBuilder("konsole","--separate","--hold","-e","shelly","upgrade","aur").start();yield List.of("Opened Shelly in a terminal to review AUR updates.");}case FLATPAK->command(List.of("flatpak","update","--user","--noninteractive"));case SNAP->command(List.of("pkexec","snap","refresh"));};}
            protected void done(){try{log.append(String.join("\n",get())+"\nCompleted.\n");setStatus("Update action completed.");}catch(Exception ex){log.append(rootMessage(ex)+"\n");setStatus("Update failed; see Activity.");}finally{busy(false,null);}}}.execute();}

    private static List<String> command(List<String> args)throws Exception{Process p=new ProcessBuilder(args).redirectErrorStream(true).start();List<String> lines=new ArrayList<>();try(BufferedReader r=new BufferedReader(new InputStreamReader(p.getInputStream(),StandardCharsets.UTF_8))){String line;while((line=r.readLine())!=null)lines.add(line);}int code=p.waitFor();if(code!=0)throw new IOException("Command exited with status "+code+(lines.isEmpty()?"":":\n"+String.join("\n",lines)));return lines;}
    private static String jsonField(String object,String field){Pattern p=Pattern.compile("\\\""+Pattern.quote(field)+"\\\"\\s*:\\s*\\\"((?:\\\\.|[^\\\"\\\\])*)\\\"");Matcher m=p.matcher(object);if(!m.find())return null;return m.group(1).replace("\\\\\"","\"").replace("\\\\n","\n").replace("\\\\r","\r").replace("\\\\t","\t").replace("\\\\\\\\","\\\\");}
    private boolean has(String name){try{return new ProcessBuilder("sh","-lc","command -v "+name).start().waitFor()==0;}catch(Exception ex){return false;}}
    private void selectionChanged(){int i=table.getSelectedRow();boolean ok=i>=0&&i<results.size();install.setEnabled(ok&&!results.get(ok?i:0).installed);remove.setEnabled(ok&&results.get(ok?i:0).installed);}
    private void busy(boolean on,String message){int i=table.getSelectedRow();boolean ok=i>=0&&i<results.size()&&!on;install.setEnabled(ok&&!results.get(ok?i:0).installed);remove.setEnabled(ok&&results.get(ok?i:0).installed);if(message!=null)setStatus(message);}
    private void setStatus(String s){status.setText("  "+s);}private void error(String t,String m){setStatus(m);JOptionPane.showMessageDialog(this,m,t,JOptionPane.ERROR_MESSAGE);}
    private static String rootMessage(Throwable t){while(t.getCause()!=null)t=t.getCause();return t.getMessage()==null?t.toString():t.getMessage();}
    private JPanel panel(LayoutManager l){JPanel p=new JPanel(l);p.setBackground(PANEL);return p;}
    private JLabel label(String s,int n,Color c,boolean bold){JLabel l=new JLabel(s);l.setForeground(c);l.setFont(new Font("SansSerif",bold?1:0,n));return l;}
    private static JButton button(String s,boolean primary){JButton b=new JButton(s);b.setFocusPainted(false);b.setBorder(new CompoundBorder(new LineBorder(primary?ROSE:BORDER),new EmptyBorder(8,15,8,15)));b.setBackground(primary?ROSE:RAISED);b.setForeground(primary?BG:TEXT);b.setFont(new Font("SansSerif",1,12));return b;}
    private void styleField(JTextField f){f.setFont(new Font("SansSerif",0,14));f.setForeground(TEXT);f.setCaretColor(PINK);f.setBackground(RAISED);f.setBorder(new CompoundBorder(new LineBorder(BORDER),new EmptyBorder(9,11,9,11)));}
    public static void main(String[]args){SwingUtilities.invokeLater(()->{try{UIManager.setLookAndFeel(UIManager.getCrossPlatformLookAndFeelClassName());}catch(Exception ignored){}new SoftwareHub().setVisible(true);});}
}
