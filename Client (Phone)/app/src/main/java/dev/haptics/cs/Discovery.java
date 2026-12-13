package dev.haptics.cs;

import android.os.SystemClock;
import java.io.IOException;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

// Only search while the connection screen is visible. Replies return to the
// ephemeral source port, so the phone doesn't need a multicast lock.
final class Discovery extends Thread {
    interface Listener { void found(String name, String ip, int port); }
    private final Listener listener;
    private volatile DatagramSocket socket;

    Discovery(Listener listener) {
        super("HaptiCS discovery");
        this.listener = listener;
    }

    void stopSearch() {
        interrupt();
        DatagramSocket active = socket;
        if (active != null) active.close();
    }

    @Override public void run() {
        while (!isInterrupted()) {
            try (DatagramSocket udp = new DatagramSocket()) {
                socket = udp;
                udp.setBroadcast(true);
                udp.setSoTimeout(500);
                InetAddress broadcast = InetAddress.getByName("255.255.255.255");
                byte[] buffer = new byte[256];
                while (!isInterrupted()) {
                    String nonce = UUID.randomUUID().toString();
                    byte[] query = ("HAPTICS/1 FIND " + nonce).getBytes(StandardCharsets.US_ASCII);
                    udp.send(new DatagramPacket(query, query.length, broadcast, 38765));
                    long until = SystemClock.elapsedRealtime() + 2500;
                    while (!isInterrupted() && SystemClock.elapsedRealtime() < until) {
                        DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
                        try { udp.receive(packet); }
                        catch (SocketTimeoutException timeout) { continue; }
                        if (packet.getPort() != 38765 || !(packet.getAddress() instanceof Inet4Address))
                            continue;
                        String[] fields = new String(buffer, 0, packet.getLength(),
                            StandardCharsets.US_ASCII).split(" ");
                        if (fields.length != 4 || !fields[0].equals("HAPTICS/1")
                                || !fields[1].equals(nonce) || !fields[2].matches("[0-9]{1,5}")
                                || !fields[3].matches("[a-zA-Z0-9_.-]{1,63}")) continue;
                        int port = Integer.parseInt(fields[2]);
                        if (port > 0 && port <= 65535)
                            listener.found(fields[3], packet.getAddress().getHostAddress(), port);
                    }
                }
            } catch (IOException | SecurityException e) {
                if (isInterrupted()) return;
                try { Thread.sleep(2500); }
                catch (InterruptedException stopped) { return; }
            }
        }
    }
}
