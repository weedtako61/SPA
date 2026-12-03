/**
 * Generated from the FastAPI OpenAPI document.
 * Refresh with: npm run gen:api (backend must be running on localhost:8000).
 *
 * Endpoint-specific client models live in types.ts so that API responses remain
 * convenient to consume even where FastAPI currently returns generic dictionaries.
 */
export interface paths {
  "/api/v1/services": {
    get: {
      parameters?: {
        query?: {
          category?: string | null;
          page?: number;
          page_size?: number;
        };
      };
      responses: {
        200: {
          content: {
            "application/json": {
              items: unknown[];
              page: number;
              page_size: number;
              total: number;
            };
          };
        };
      };
    };
  };
  "/api/v1/availability": {
    get: {
      parameters: {
        query: {
          service_id: number;
          date: string;
          master_id?: number | null;
          addon_ids?: number[];
        };
      };
      responses: {
        200: {
          content: {
            "application/json": {
              service_id: number;
              date: string;
              timezone: string;
              slots: Array<{
                start_at: string;
                end_at: string;
                master_id: number | null;
                room_id: number;
              }>;
            };
          };
        };
      };
    };
  };
}
