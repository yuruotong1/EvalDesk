"""Entry point shared by the desktop launcher and the stdio MCP server."""
import os
import sys
import ssl
import certifi

if not ssl.get_default_verify_paths().cafile:
    os.environ.setdefault('SSL_CERT_FILE', certifi.where())

if __name__ == '__main__':
    if '--mcp' in sys.argv:
        import bridge
        bridge.run()
    else:
        import desk
        if '--no-browser' not in sys.argv:
            sys.argv.append('--open')
        try:
            desk.main()
        except KeyboardInterrupt:
            pass
