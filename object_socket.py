import socket
import select
import pickle
import datetime

from typing import *


class ObjectSocketParams:
    OBJECT_HEADER_SIZE_BYTES = 4
    DEFAULT_TIMEOUT_S = 1
    CHUNK_SIZE_BYTES = 1024


class ObjectSenderSocket:
    ip: str
    port: int
    sock: socket.socket
    conn: socket.socket
    print_when_awaiting_receiver: bool
    print_when_sending_object: bool

    def __init__(self, ip: str, port: int,
                 print_when_awaiting_receiver: bool = False,
                 print_when_sending_object: bool = False):
        """Initializes the sender socket and waits for a receiver to connect.

        Creates a TCP socket, binds it to the given IP and port, and blocks
        execution until a receiver connects (via await_receiver_conection).

        Args:
            ip (str): The IP address to bind the socket to (e.g. '127.0.0.1').
            port (int): The port number to bind the socket to.
            print_when_awaiting_receiver (bool, optional): If True, prints a
                message while waiting for a receiver to connect, and another
                when the connection is established. Defaults to False (no
                messages printed).
            print_when_sending_object (bool, optional): If True, prints a
                message each time an object is successfully sent. Defaults to
                False (no messages printed).

        Returns:
            None
        """
        self.ip = ip
        self.port = port

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind((self.ip, self.port))
        self.conn = None

        self.print_when_awaiting_receiver = print_when_awaiting_receiver
        self.print_when_sending_object = print_when_sending_object

        self.await_receiver_conection()

    def await_receiver_conection(self):
        """Blocks execution until a receiver connects to this socket.

        Puts the socket in listening mode (queue size of 1) and waits for
        a single incoming connection. Once a receiver connects, stores the
        connection in self.conn. If print_when_awaiting_receiver is True,
        prints status messages before and after the connection is made.

        Args:
            None

        Returns:
            None
        """

        if self.print_when_awaiting_receiver:
            print(f'[{datetime.datetime.now()}][ObjectSenderSocket/{self.ip}:{self.port}] awaiting receiver connection...')

        self.sock.listen(1)
        self.conn, _ = self.sock.accept()

        if self.print_when_awaiting_receiver:
            print(f'[{datetime.datetime.now()}][ObjectSenderSocket/{self.ip}:{self.port}] receiver connected')

    def close(self):
        """Closes the connection to the receiver.

        Closes the active connection socket (self.conn) and sets it to None,
        marking this sender as disconnected.

        Args:
            None

        Returns:
            None
        """
        self.conn.close()
        self.conn = None

    def is_connected(self) -> bool:
        """Checks whether a receiver is currently connected.

        Args:
            None

        Returns:
            bool: True if a connection is active (self.conn is not None),
                False otherwise.
        """
        return self.conn is not None

    def send_object(self, obj: Any):
        """Serializes and sends a Python object to the connected receiver.

        Pickles the given object, sends its size as a fixed-size header
        (OBJECT_HEADER_SIZE_BYTES bytes, little-endian), followed by the
        pickled data itself. If print_when_sending_object is True, prints
        a message with the size of the object sent.

        Args:
            obj (Any): The Python object to send. Must be picklable.

        Returns:
            None
        """
        data = pickle.dumps(obj)
        data_size = len(data)
        data_size_encoded = data_size.to_bytes(ObjectSocketParams.OBJECT_HEADER_SIZE_BYTES, 'little')
        self.conn.sendall(data_size_encoded)
        self.conn.sendall(data)
        if self.print_when_sending_object:
            print(f'[{datetime.datetime.now()}][ObjectSenderSocket/{self.ip}:{self.port}] Sent object of size {data_size} bytes.')



class ObjectReceiverSocket:
    ip: str
    port: int
    conn: socket.socket
    print_when_connecting_to_sender: bool
    print_when_receiving_object: bool

    def __init__(self, ip: str, port: int,
                 print_when_connecting_to_sender: bool = False,
                 print_when_receiving_object: bool = False):
        """Initializes the receiver and connects it to a sender.

        Stores the given connection parameters and immediately attempts to
        connect to a sender socket already listening on the given ip/port
        (via connect_to_sender).

        Args:
            ip (str): The IP address of the sender to connect to (e.g. '127.0.0.1').
            port (int): The port number the sender is listening on.
            print_when_connecting_to_sender (bool, optional): If True, prints a
                message while attempting to connect, and another once connected.
                Defaults to False (no messages printed).
            print_when_receiving_object (bool, optional): If True, prints a
                message each time an object is successfully received. Defaults
                to False (no messages printed).

        Returns:
            None
        """
        self.ip = ip
        self.port = port
        self.print_when_connecting_to_sender = print_when_connecting_to_sender
        self.print_when_receiving_object = print_when_receiving_object

        self.connect_to_sender()

    def connect_to_sender(self):
        """Connects this socket to a sender that is already listening.

        Creates a TCP socket and connects it to the sender at self.ip/self.port,
        storing the resulting connection in self.conn. If
        print_when_connecting_to_sender is True, prints status messages before
        and after the connection is made.

        Args:
            None

        Returns:
            None
        """

        if self.print_when_connecting_to_sender:
            print(f'[{datetime.datetime.now()}][ObjectReceiverSocket/{self.ip}:{self.port}] connecting to sender...')

        self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn.connect((self.ip, self.port))

        if self.print_when_connecting_to_sender:
            print(f'[{datetime.datetime.now()}][ObjectReceiverSocket/{self.ip}:{self.port}] connected to sender')

    def close(self):
        """Closes the connection to the sender.

        Closes the active connection socket (self.conn) and sets it to None,
        marking this receiver as disconnected.

        Args:
            None

        Returns:
            None
        """
        self.conn.close()
        self.conn = None

    def is_connected(self) -> bool:
        """Checks whether this socket is currently connected to a sender.

        Args:
            None

        Returns:
            bool: True if a connection is active (self.conn is not None),
                False otherwise.
        """
        return self.conn is not None

    def recv_object(self) -> Any:
        """Receives and deserializes one Python object sent by the sender.

        First reads the object's size (via _recv_object_size), then reads
        exactly that many bytes (via _recv_all), and unpickles them back into
        a Python object. If print_when_receiving_object is True, prints a
        message with the size of the object received.

        Args:
            None

        Returns:
            Any: The Python object that was sent by the sender.

        Raises:
            socket.error: If the timeout elapses before all the expected
                bytes are received.
        """
        obj_size_bytes = self._recv_object_size()
        data = self._recv_all(obj_size_bytes)
        obj = pickle.loads(data)
        if self.print_when_receiving_object:
            print(f'[{datetime.datetime.now()}][ObjectReceiverSocket/{self.ip}:{self.port}] Received object of size {obj_size_bytes} bytes.')
        return obj

    def _recv_with_timeout(self, n_bytes: int, timeout_s: float = ObjectSocketParams.DEFAULT_TIMEOUT_S) -> Optional[bytes]:
        """Attempts to receive up to n_bytes from the connection, with a timeout.

        Uses select.select to wait until the socket has data available to read,
        or until timeout_s seconds have elapsed with no data.

        Args:
            n_bytes (int): The maximum number of bytes to read in this call.
            timeout_s (float, optional): How many seconds to wait for data to
                become available before giving up. Defaults to
                ObjectSocketParams.DEFAULT_TIMEOUT_S (1 second) if not given.

        Returns:
            Optional[bytes]: The bytes received (up to n_bytes), or None if
                the timeout elapsed with no data available.
        """
        rlist, _1, _2 = select.select([self.conn], [], [], timeout_s)
        if rlist:
            data = self.conn.recv(n_bytes)
            return data
        else:
            return None  # Only returned on timeout

    def _recv_all(self, n_bytes: int, timeout_s: float = ObjectSocketParams.DEFAULT_TIMEOUT_S) -> bytes:
        """Receives exactly n_bytes from the connection, reading in chunks.

        Repeatedly calls _recv_with_timeout in chunks of at most
        ObjectSocketParams.CHUNK_SIZE_BYTES, accumulating data until n_bytes
        have been received in total.

        Args:
            n_bytes (int): The exact total number of bytes to receive.
            timeout_s (float, optional): How many seconds to wait for each
                chunk of data before giving up. Defaults to
                ObjectSocketParams.DEFAULT_TIMEOUT_S (1 second) if not given.

        Returns:
            bytes: The concatenated bytes received, of length n_bytes.

        Raises:
            socket.error: If timeout_s elapses without receiving any new data
                before n_bytes have been fully received.
        """
        data = []
        left_to_recv = n_bytes
        while left_to_recv > 0:
            desired_chunk_size = min(ObjectSocketParams.CHUNK_SIZE_BYTES, left_to_recv)
            chunk = self._recv_with_timeout(desired_chunk_size, timeout_s)
            if chunk is not None:
                data += [chunk]
                left_to_recv -= len(chunk)
            else:  # no more data incoming, timeout
                bytes_received = sum(map(len, data))
                raise socket.error(f'Timeout elapsed without any new data being received. '
                                   f'{bytes_received} / {n_bytes} bytes received.')
        data = b''.join(data)
        return data

    def _recv_object_size(self) -> int:
        """Receives and decodes the size header of the next incoming object.

        Reads OBJECT_HEADER_SIZE_BYTES bytes (via _recv_all) and decodes them
        as a little-endian unsigned integer, representing the size in bytes
        of the pickled object that follows.

        Args:
            None

        Returns:
            int: The size, in bytes, of the upcoming pickled object.
        """
        data = self._recv_all(ObjectSocketParams.OBJECT_HEADER_SIZE_BYTES)
        obj_size_bytes = int.from_bytes(data, 'little')
        return obj_size_bytes
