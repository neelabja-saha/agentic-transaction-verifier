from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from dotenv import load_dotenv
import os

load_dotenv()

PRIVATE_KEY_PATH = "keys/root_private.pem"
PUBLIC_KEY_PATH = "keys/root_public.pem"
KEY_PASSWORD = os.getenv("ROOT_KEY_PASSWORD", "").encode("utf-8")


def generate_key_pair():
    """Generate and save RSA key pair to keys/ directory."""
    os.makedirs("keys", exist_ok=True)

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    # Save private key — password protected
    with open(PRIVATE_KEY_PATH, "wb") as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.BestAvailableEncryption(KEY_PASSWORD)
        ))

    # Save public key — no password needed
    with open(PUBLIC_KEY_PATH, "wb") as f:
        f.write(private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ))

    print("[root_authority] RSA key pair generated and saved to keys/")
    return private_key


def load_private_key():
    """Load private key from disk. Generate if not present."""
    if not os.path.exists(PRIVATE_KEY_PATH):
        generate_key_pair()

    with open(PRIVATE_KEY_PATH, "rb") as f:
        return serialization.load_pem_private_key(
            f.read(),
            password=KEY_PASSWORD
        )


def load_public_key():
    """Load public key from disk. Generate if not present."""
    if not os.path.exists(PUBLIC_KEY_PATH):
        generate_key_pair()

    with open(PUBLIC_KEY_PATH, "rb") as f:
        return serialization.load_pem_public_key(f.read())


def get_public_key_pem():
    """Return public key as PEM string — used by Verifier."""
    public_key = load_public_key()
    return public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("utf-8")


if __name__ == "__main__":
    generate_key_pair()
    print("[root_authority] Public key:")
    print(get_public_key_pem())