"""Desktop entry point for the Skills canvas."""
import sys
import desk

if __name__ == '__main__':
    if '--mcp' in sys.argv:
        sys.exit('This version of EvalDesk no longer runs an MCP server.')
    if '--no-browser' not in sys.argv:
        sys.argv.append('--open')
    try:
        desk.main()
    except KeyboardInterrupt:
        pass
