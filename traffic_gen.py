import os
import time
import random
import threading
import subprocess

stop_event = threading.Event()

def start_server(host, port):
    host.popen(
        f'iperf3 -s -p {port}',
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def start_infinite_client(src_host, dst_ip, port, bandwidth, use_udp=False):
    udp_flag = '-u' if use_udp else ''
    cmd = f'iperf3 -c {dst_ip} -p {port} {udp_flag} -b {bandwidth} -t 0'
    src_host.popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def db_burst_worker(src_host, dst_ip, port):
    while not stop_event.is_set():
        duration = random.randint(3, 8)
        pause = random.randint(1, 4)
        bw = f'{random.randint(200, 500)}K'

        cmd = f'iperf3 -c {dst_ip} -p {port} -b {bw} -t {duration}'
        proc = src_host.popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        proc.wait()
        stop_event.wait(pause)

def start_traffic(net):
    stop_event.clear()

    ftp_srv = net.get('ftp_srv')  # 10.0.0.1
    db_srv = net.get('db_srv')    # 10.0.0.2
    ftp_usr = net.get('ftp_usr')  # 10.0.0.3
    db_usr1 = net.get('db_usr1')  # 10.0.0.4
    db_usr2 = net.get('db_usr2')  # 10.0.0.5

    print("*** Uruchamianie serwerów iperf3 na hostach...")
    for p in [5001, 5002, 5003, 5201, 5207]:
        start_server(ftp_srv, p)

    for p in [5101, 5102, 5103, 5104]:
        start_server(db_srv, p)

    for p in [5202, 5204]:
        start_server(ftp_usr, p)
    start_server(db_usr1, 5203)
    for p in [5205, 5206]:
        start_server(db_usr2, p)

    time.sleep(2)

    print("*** Start 3 ciągłych przepływów FTP (ftp_usr -> ftp_srv)...")
    start_infinite_client(ftp_usr, '10.0.0.1', 5001, '400K')
    start_infinite_client(ftp_usr, '10.0.0.1', 5002, '400K')
    start_infinite_client(ftp_usr, '10.0.0.1', 5003, '300K')

    print("*** Start 4 cyklicznych przepływów DB (db_usr1, db_usr2 -> db_srv)...")
    db_tasks = [
        (db_usr1, '10.0.0.2', 5101),
        (db_usr1, '10.0.0.2', 5102),
        (db_usr2, '10.0.0.2', 5103),
        (db_usr2, '10.0.0.2', 5104),
    ]
    for src, ip, port in db_tasks:
        t = threading.Thread(target=db_burst_worker, args=(src, ip, port), daemon=True)
        t.start()

    print("*** Start 7 przepływów tła (mesh między wszystkimi hostami)...")
    start_infinite_client(db_usr1, '10.0.0.1', 5201, '200K', use_udp=True)
    start_infinite_client(db_usr2, '10.0.0.3', 5202, '200K', use_udp=True)
    start_infinite_client(ftp_srv, '10.0.0.4', 5203, '200K', use_udp=False)
    start_infinite_client(db_srv,  '10.0.0.3', 5204, '200K', use_udp=False)
    start_infinite_client(ftp_usr, '10.0.0.5', 5205, '150K', use_udp=True)
    start_infinite_client(db_usr1, '10.0.0.5', 5206, '150K', use_udp=False)
    start_infinite_client(db_srv,  '10.0.0.1', 5207, '250K', use_udp=False)

    print("*** Generator aktywny: 14 przepływów działa w tle w nieskończoność.")

def stop_traffic():
    print("*** Zatrzymywanie generatora ruchu...")
    stop_event.set()
    os.system('sudo killall -9 iperf3 2>/dev/null')