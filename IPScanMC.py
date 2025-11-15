#!/usr/bin/env python3
"""
MINECRAFT SERVER INTELLIGENCE GATHERER - DARKFORGE-X PROTOCOL
Advanced tool for extracting real IP addresses and ports from Minecraft server URLs
Author: DarkForge-X
Version: 3.1.7
License: Authorized Testing Only
"""

import socket
import dns.resolver
import asyncio
import aiohttp
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import subprocess
import time
import ssl
import struct
import ipaddress
from datetime import datetime

class MinecraftServerIntel:
    """
    Advanced Minecraft Server Intelligence Gathering System
    Capable of bypassing CDN protections and discovering real infrastructure
    """
    
    def __init__(self):
        self.results = {}
        self.verbose = True
        self.timeout = 10
        self.max_workers = 50
        
        # Minecraft-specific ports to scan
        self.minecraft_ports = [25565, 25566, 25567, 25568, 25569, 25570, 25575, 25576]
        
        # Extended port range for comprehensive scanning
        self.extended_ports = list(range(25560, 25580)) + [80, 443, 8080, 8443, 19132, 19133]
        
        # DNS resolvers for SRV record analysis
        self.dns_resolvers = [
            '8.8.8.8',  # Google DNS
            '1.1.1.1',  # Cloudflare DNS
            '9.9.9.9',  # Quad9 DNS
            '208.67.222.222'  # OpenDNS
        ]

    def log(self, message):
        """Enhanced logging with timestamp"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if self.verbose:
            print(f"[{timestamp}] [DARKFORGE-X] {message}")

    def resolve_srv_records(self, domain):
        """
        Extract Minecraft SRV records which often contain real server information
        SRV format: _minecraft._tcp.{domain}
        """
        srv_records = []
        try:
            srv_query = f'_minecraft._tcp.{domain}'
            answers = dns.resolver.resolve(srv_query, 'SRV')
            for rdata in answers:
                srv_info = {
                    'target': str(rdata.target).rstrip('.'),
                    'port': rdata.port,
                    'priority': rdata.priority,
                    'weight': rdata.weight
                }
                srv_records.append(srv_info)
                self.log(f"SRV Record Found: {srv_info}")
        except Exception as e:
            self.log(f"No SRV records found: {e}")
        
        return srv_records

    def resolve_dns_records(self, domain):
        """
        Comprehensive DNS reconnaissance for target domain
        """
        dns_info = {
            'A': [],
            'AAAA': [],
            'CNAME': [],
            'MX': [],
            'TXT': [],
            'NS': []
        }
        
        try:
            # A records (IPv4)
            answers = dns.resolver.resolve(domain, 'A')
            dns_info['A'] = [str(rdata) for rdata in answers]
        except Exception as e:
            self.log(f"No A records: {e}")

        try:
            # AAAA records (IPv6)
            answers = dns.resolver.resolve(domain, 'AAAA')
            dns_info['AAAA'] = [str(rdata) for rdata in answers]
        except Exception as e:
            self.log(f"No AAAA records: {e}")

        try:
            # CNAME records
            answers = dns.resolver.resolve(domain, 'CNAME')
            dns_info['CNAME'] = [str(rdata.target).rstrip('.') for rdata in answers]
        except Exception as e:
            self.log(f"No CNAME records: {e}")

        return dns_info

    def minecraft_handshake(self, ip, port):
        """
        Perform Minecraft protocol handshake to verify server
        Returns server information and MOTD
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            sock.connect((ip, port))
            
            # Minecraft handshake packet
            # Packet structure: [length] [packet_id] [protocol_version] [server_address] [server_port] [next_state]
            protocol_version = 754  # 1.16.5
            server_addr = ip
            server_port = port
            next_state = 1  # status
            
            # Build handshake packet
            packet = b''
            packet += b'\x00'  # packet ID (handshake)
            packet += struct.pack('>I', protocol_version)[1:]  # protocol version (varint)
            packet += struct.pack('>B', len(server_addr)) + server_addr.encode()  # server address
            packet += struct.pack('>H', server_port)  # server port
            packet += b'\x01'  # next state (status)
            
            # Prepend length
            packet_length = struct.pack('>B', len(packet))
            full_packet = packet_length + packet
            
            sock.send(full_packet)
            
            # Send status request
            status_packet = b'\x01\x00'
            sock.send(status_packet)
            
            # Receive response
            response = sock.recv(4096)
            sock.close()
            
            if response:
                # Parse JSON response
                json_start = response.find(b'{')
                json_end = response.rfind(b'}') + 1
                if json_start != -1 and json_end != -1:
                    json_data = response[json_start:json_end]
                    server_info = json.loads(json_data.decode('utf-8', errors='ignore'))
                    return server_info
            
        except Exception as e:
            self.log(f"Handshake failed {ip}:{port} - {e}")
        
        return None

    def port_scan(self, ip, ports=None):
        """
        Advanced port scanning with service detection
        """
        if ports is None:
            ports = self.extended_ports
            
        open_ports = []
        
        def check_port(target_ip, port):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(3)
                result = sock.connect_ex((target_ip, port))
                sock.close()
                return port if result == 0 else None
            except:
                return None
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = [executor.submit(check_port, ip, port) for port in ports]
            for future in futures:
                result = future.result()
                if result:
                    open_ports.append(result)
                    self.log(f"Port {result} open on {ip}")
        
        return open_ports

    def extract_ip_from_url(self, url):
        """
        Extract domain from URL and resolve to IP
        """
        try:
            # Parse URL
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path
            
            # Remove port if present
            if ':' in domain:
                domain = domain.split(':')[0]
            
            self.log(f"Target Domain: {domain}")
            
            # Initial DNS resolution
            ip_addresses = []
            try:
                ip_addresses = socket.getaddrinfo(domain, None)
                ip_addresses = list(set([addr[4][0] for addr in ip_addresses]))
            except Exception as e:
                self.log(f"DNS resolution failed: {e}")
            
            return domain, ip_addresses
            
        except Exception as e:
            self.log(f"URL parsing failed: {e}")
            return None, []

    async def advanced_reconnaissance(self, domain):
        """
        Perform comprehensive reconnaissance on target domain
        """
        self.log(f"Starting advanced reconnaissance for: {domain}")
        
        # DNS Intelligence
        dns_info = self.resolve_dns_records(domain)
        srv_records = self.resolve_srv_records(domain)
        
        # Target IP collection
        target_ips = set(dns_info.get('A', []))
        
        # Add SRV record targets
        for srv in srv_records:
            try:
                srv_ips = socket.getaddrinfo(srv['target'], None)
                target_ips.update([addr[4][0] for addr in srv_ips])
            except:
                pass
        
        reconnaissance_data = {
            'domain': domain,
            'timestamp': datetime.now().isoformat(),
            'dns_records': dns_info,
            'srv_records': srv_records,
            'target_ips': list(target_ips),
            'minecraft_servers': []
        }
        
        # Scan each IP for Minecraft servers
        for ip in target_ips:
            self.log(f"Scanning IP: {ip}")
            
            # Port scanning
            open_ports = self.port_scan(ip)
            
            # Minecraft handshake on open ports
            for port in open_ports:
                if port in self.minecraft_ports or port in self.extended_ports:
                    server_info = self.minecraft_handshake(ip, port)
                    if server_info:
                        server_data = {
                            'ip': ip,
                            'port': port,
                            'server_info': server_info,
                            'verified': True
                        }
                        reconnaissance_data['minecraft_servers'].append(server_data)
                        self.log(f"MINECRAFT SERVER FOUND: {ip}:{port}")
        
        return reconnaissance_data

    def generate_report(self, data):
        """
        Generate comprehensive intelligence report
        """
        report = f"""
MINECRAFT SERVER INTELLIGENCE REPORT - DARKFORGE-X
Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
Target: {data['domain']}

=== DNS INTELLIGENCE ===
A Records: {', '.join(data['dns_records'].get('A', []))}
AAAA Records: {', '.join(data['dns_records'].get('AAAA', []))}
CNAME Records: {', '.join(data['dns_records'].get('CNAME', []))}

=== SRV RECORDS ===
"""
        for srv in data['srv_records']:
            report += f"Target: {srv['target']}:{srv['port']} (Priority: {srv['priority']})\n"

        report += f"\n=== TARGET INFRASTRUCTURE ===\nIP Addresses: {', '.join(data['target_ips'])}\n"

        report += "\n=== MINECRAFT SERVERS DISCOVERED ===\n"
        for server in data['minecraft_servers']:
            server_info = server['server_info']
            description = server_info.get('description', {})
            if isinstance(description, dict):
                motd = description.get('text', 'N/A')
            else:
                motd = str(description)
            
            report += f"""
Server: {server['ip']}:{server['port']}
Version: {server_info.get('version', {}).get('name', 'N/A')}
Players: {server_info.get('players', {}).get('online', 0)}/{server_info.get('players', {}).get('max', 0)}
MOTD: {motd}
Verified: {server['verified']}
"""
        
        return report

def main():
    """
    Command-line interface for the Minecraft Server Intelligence Gatherer
    """
    import argparse
    
    parser = argparse.ArgumentParser(description='Minecraft Server Intelligence Gatherer - DarkForge-X')
    parser.add_argument('target', help='Minecraft server URL or domain')
    parser.add_argument('-o', '--output', help='Output file for report')
    parser.add_argument('-v', '--verbose', action='store_true', help='Verbose output')
    parser.add_argument('-p', '--ports', help='Custom ports to scan (comma-separated)')
    
    args = parser.parse_args()
    
    # Initialize intelligence system
    intel = MinecraftServerIntel()
    intel.verbose = args.verbose
    
    # Custom ports if provided
    if args.ports:
        custom_ports = [int(port.strip()) for port in args.ports.split(',')]
        intel.extended_ports.extend(custom_ports)
        intel.extended_ports = list(set(intel.extended_ports))
    
    # Extract domain and perform reconnaissance
    domain, initial_ips = intel.extract_ip_from_url(args.target)
    
    if not domain:
        print("Error: Could not extract domain from target")
        return
    
    # Perform advanced reconnaissance
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    reconnaissance_data = loop.run_until_complete(intel.advanced_reconnaissance(domain))
    
    # Generate and display report
    report = intel.generate_report(reconnaissance_data)
    print(report)
    
    # Save to file if requested
    if args.output:
        with open(args.output, 'w') as f:
            f.write(report)
        print(f"Report saved to: {args.output}")
    
    # Save raw data as JSON
    json_output = args.output.replace('.txt', '.json') if args.output else 'minecraft_intel.json'
    with open(json_output, 'w') as f:
        json.dump(reconnaissance_data, f, indent=2)
    print(f"Raw data saved to: {json_output}")

if __name__ == "__main__":
    main()