# desc: Show this computer's name and IP addresses
import socket

name = socket.gethostname()
print("Host:", name)
try:
    for address in sorted({item[4][0] for item in socket.getaddrinfo(name, None)}):
        print("IP:  ", address)
except OSError as error:
    print("Could not look up addresses:", error)
