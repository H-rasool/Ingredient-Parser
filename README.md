# Ingredient Parser API

A FastAPI service that fetches product ingredients from MongoDB (Open Food Facts database) and parses them using NLP to extract structured ingredient information including names, amounts, preparation methods, and comments.

## Overview

This project provides a RESTful API for accessing and parsing ingredient data from the Open Food Facts (OFF) database stored in MongoDB. It uses the `ingredient-parser-nlp` library to intelligently parse ingredient lists and extract structured information such as:

- **Ingredient name**: The main ingredient
- **Amount**: Quantity and unit (e.g., "2 cups", "500g")
- **Preparation**: How the ingredient is prepared (e.g., "chopped", "diced")
- **Comment**: Additional notes or modifiers
- **Confidence**: Parsing confidence score

## Features

- 🔍 **Smart Ingredient Splitting**: Intelligently splits ingredient lists while preserving nested groups (parentheses, brackets, braces)
- 📊 **Structured Parsing**: Extracts structured data from free-form ingredient text
- 🌐 **RESTful API**: Clean, well-documented API endpoints
- 📱 **HTML View**: Human-readable HTML output for quick inspection
- 🔄 **Batch Processing**: Support for parsing multiple products at once
- 🛡️ **Error Handling**: Graceful error handling with detailed error messages
- 🎯 **Language Preference**: Prefers English ingredient text when available

## Technology Stack

- **FastAPI**: Modern, fast web framework for building APIs
- **PyMongo**: MongoDB driver for Python
- **ingredient-parser-nlp**: NLP library for parsing ingredient lists
- **Pydantic**: Data validation using Python type annotations
- **NLTK**: Natural Language Toolkit for text processing
- **python-dotenv**: Environment variable management

## Prerequisites

- Python 3.9 or higher
- MongoDB instance (local or remote) with Open Food Facts data
- Access to the MongoDB database containing product information

## Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd "Ingredient Parser Test"
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**:
   - On Windows:
     ```bash
     venv\Scripts\activate
     ```
   - On Linux/Mac:
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies**:
   ```bash
   pip install fastapi uvicorn pymongo ingredient-parser-nlp pydantic python-dotenv nltk
   ```

   Or if you have a `requirements.txt` file:
   ```bash
   pip install -r requirements.txt
   ```

5. **Download NLTK data** (if not automatically downloaded):
   ```python
   import nltk
   nltk.download("averaged_perceptron_tagger_eng")
   ```

## Configuration

Create a `.env` file in the project root with the following variables:

```env
MONGO_URI=mongodb://localhost:27017
MONGO_DB=off
MONGO_COLLECTION=products
```

### Environment Variables

- `MONGO_URI`: MongoDB connection string (default: `mongodb://localhost:27017`)
- `MONGO_DB`: Database name (default: `off`)
- `MONGO_COLLECTION`: Collection name (default: `products`)

## Running the Application

1. **Start the FastAPI server**:
   ```bash
   uvicorn app:app --reload
   ```

2. **Access the API**:
   - API Base URL: `http://localhost:8000`
   - Interactive API Documentation: `http://localhost:8000/docs`
   - Alternative API Documentation: `http://localhost:8000/redoc`

## API Endpoints

### 1. Get Raw Ingredients by Barcode

Retrieve the raw ingredient text for a specific product.

**Endpoint**: `GET /ingredients/{barcode}`

**Example**:
```bash
curl http://localhost:8000/ingredients/3017620422003
```

**Response**:
```json
{
  "barcode": "3017620422003",
  "ingredients": "Sugar, cocoa butter, cocoa mass, milk powder, emulsifier: lecithins, vanilla extract"
}
```

### 2. List Ingredients (Multiple Products)

Retrieve raw ingredients for multiple products.

**Endpoint**: `GET /ingredients?limit=20`

**Query Parameters**:
- `limit` (optional): Number of products to return (1-200, default: 20)

**Example**:
```bash
curl http://localhost:8000/ingredients?limit=10
```

### 3. Parse Ingredients by Barcode

Parse and extract structured information from ingredients for a specific product.

**Endpoint**: `GET /ingredients/{barcode}/parsed`

**Example**:
```bash
curl http://localhost:8000/ingredients/3017620422003/parsed
```

**Response**:
```json
{
  "barcode": "3017620422003",
  "ingredients_raw": "Sugar, cocoa butter, cocoa mass, milk powder, emulsifier: lecithins, vanilla extract",
  "parsed": [
    {
      "raw": "Sugar",
      "name": "Sugar",
      "amount": null,
      "preparation": null,
      "comment": null,
      "confidence": 0.95
    },
    {
      "raw": "cocoa butter",
      "name": "cocoa butter",
      "amount": null,
      "preparation": null,
      "comment": null,
      "confidence": 0.92
    }
  ]
}
```

### 4. Batch Parse Ingredients

Parse ingredients for multiple products at once.

**Endpoint**: `GET /ingredients/parsed?limit=10`

**Query Parameters**:
- `limit` (optional): Number of products to parse (1-50, default: 10)

**Example**:
```bash
curl http://localhost:8000/ingredients/parsed?limit=5
```

**Note**: Keep the limit modest as parsing is CPU-intensive.

### 5. HTML View of Parsed Ingredients

View parsed ingredients in a human-readable HTML format.

**Endpoint**: `GET /ingredients/{barcode}/parsed/html`

**Example**:
```bash
# Open in browser
http://localhost:8000/ingredients/3017620422003/parsed/html
```

## Response Models

### IngredientOut
```json
{
  "barcode": "string",
  "ingredients": "string | null"
}
```

### ParsedItem
```json
{
  "raw": "string",
  "name": "string | null",
  "amount": {
    "quantity": "number | null",
    "unit": "string | null"
  } | null,
  "preparation": "string | null",
  "comment": "string | null",
  "confidence": "number | null",
  "error": "string | null"
}
```

### ParsedResponse
```json
{
  "barcode": "string",
  "ingredients_raw": "string | null",
  "parsed": [ParsedItem]
}
```

## How It Works

1. **Data Retrieval**: The service queries MongoDB for product data using barcode or product code.

2. **Ingredient Extraction**: It extracts ingredient text, preferring English (`ingredients_text_en`) over generic (`ingredients_text`) fields.

3. **Smart Splitting**: Ingredients are split on commas while preserving nested groups in parentheses, brackets, or braces.

4. **NLP Parsing**: Each ingredient phrase is parsed using `ingredient-parser-nlp` to extract:
   - Ingredient name
   - Amount (quantity and unit)
   - Preparation method
   - Comments
   - Confidence score

5. **Error Handling**: If parsing fails for an ingredient, the error is captured and returned in the response.

## Project Structure

```
.
├── app.py                 # Main FastAPI application
├── README.md              # This file
├── .env                   # Environment variables (create this)
└── venv/                  # Virtual environment (not in git)
```

## Error Handling

- **404 Not Found**: Returned when a product with the given barcode is not found
- **Parsing Errors**: Individual ingredient parsing errors are captured and included in the response with an `error` field
- **Validation Errors**: FastAPI automatically validates query parameters and returns 422 for invalid inputs

## Development

### Running in Development Mode

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

### Testing Endpoints

You can test the API using:
- The interactive Swagger UI at `/docs`
- The ReDoc interface at `/redoc`
- Command-line tools like `curl` or `httpie`
- Python requests library

## Limitations

- Parsing is CPU-intensive; batch operations should be limited
- Requires MongoDB with Open Food Facts data structure
- NLTK data must be downloaded on first run
- Parsing accuracy depends on ingredient text quality

## Future Enhancements

Potential improvements:
- Caching parsed results
- Support for multiple languages
- Batch processing with async/await
- Database indexing optimization
- Export functionality (CSV, JSON)
- Authentication and rate limiting

## License

[Specify your license here]

## Contributing

[Add contribution guidelines if applicable]

## Support

For issues, questions, or contributions, please [open an issue or contact the maintainer].

---

**Note**: This project is designed to work with the Open Food Facts (OFF) database structure. Ensure your MongoDB instance contains products with `ingredients_text` or `ingredients_text_en` fields.
