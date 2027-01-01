"""Desktop entry point for the Skills canvas."""
import sys
import desk
import releases

if __name__ == '__main__':
    if '--verify-update-tls' in sys.argv:
        releases.tls_context()
        sys.exit(0)
    if '--mcp' in sys.argv:
        sys.exit('This version of EvalDesk no longer runs an MCP server.')
    if '--no-browser' not in sys.argv:
        sys.argv.append('--open')
    try:
        sys.exit(desk.main())
    except KeyboardInterrupt:
        pass
