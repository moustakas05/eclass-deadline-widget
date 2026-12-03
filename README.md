## Summary

This pull request introduces the initial groundwork for supporting multiple Greek universities that use Open eClass.

The goal is to make the application configurable for different universities while preserving the existing UOWM functionality.

## Changes made

- Added a predefined catalog of Greek universities in `universities.json`.
- Added a university selection menu to the login interface.
- Added university-specific credential file handling.
- Added separate SQLite database files for each university.
- Updated the startup process to use the selected university's configuration.
- Made parts of the existing CAS login handling more configurable.
- Updated the README with information about the new structure and university compatibility.

## Current limitations

- UOWM remains the only university currently marked as supported.
- Other universities are included as catalog entries, but their authentication and synchronization have not yet been implemented or verified.
- The application still uses the existing web-scraping approach.
- Open eClass API integration is **not included** in this pull request.

## Next steps

1. Investigate Open eClass API authentication and available endpoints.
2. Implement API-based course and assignment synchronization.
3. Test compatibility with additional Greek universities.
4. Improve credential storage security.

## Testing

The changes have not yet undergone full end-to-end testing. Further testing is needed on the local Windows environment.

## Review

This is an initial implementation for review. The changes should not be merged into `main` until they have been inspected and tested.
