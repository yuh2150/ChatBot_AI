# Use an official Node.js runtime as a parent image
FROM node:22-alpine

# Set working directory
WORKDIR /app

# Copy package files and install dependencies
COPY package.json yarn.lock ./

# Install dependencies with verbose output to debug issues
RUN yarn install --frozen-lockfile --verbose

# Copy the rest of the application
COPY . .

# Set environment variables
ENV NEXT_PUBLIC_LANGGRAPH_API_URL=http://127.0.0.1:8234
ENV NEXT_TELEMETRY_DISABLED=1

# Expose port
EXPOSE 3000

# Start in development mode for testing
CMD ["yarn", "dev"]
