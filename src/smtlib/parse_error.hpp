#pragma once

#include <cstddef>
#include <stdexcept>
#include <string>

namespace primo::smtlib {

class ParseError : public std::runtime_error {
 public:
  ParseError(std::string message, std::size_t offset);
  std::size_t offset() const;

 private:
  std::size_t offset_ = 0;
};

}  // namespace primo::smtlib
